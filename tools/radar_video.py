"""📡 Radar: animated maps of Central Asia for the next 72 hours — precipitation (3-hour totals, mm; snow in its own colours) and 2 m temperature (°C).
Vertical 1080×1920, the Osmon look (navy header, logo, source stamp), an hourly timeline with the moving cursor, the values of the main cities on the map.
Data: the bot's own ECMWF files (prob/fetch.py): prob.npz (amt: ensemble-mean precipitation per window, log-coded) and wx.npz (T, °C). Nothing is fetched here.
Usage: python tools/radar_video.py out [prob.npz wx.npz] [--fixture] [--langs ru,uz,en] [--which precip,temp] [--hours 72] [--sub 3]
→ out/radar_precip_<lang>.mp4, out/radar_temp_<lang>.mp4, out/radar.json (run, built, start, hours, tz)"""
import sys, os, json, math, pathlib, argparse, subprocess, datetime as dt
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, LinearSegmentedColormap, BoundaryNorm
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from scipy.ndimage import zoom, map_coordinates, gaussian_filter
import video_config as VC
from prob.brand import mark, seal
BC = VC.BRAND_COLORS
plt.rcParams['font.family'] = [VC.FONT_FAMILY, 'DejaVu Sans']

W_, H_, DPI = 1080, 1920, 100

TAS = (69.24, 41.31)   # Tashkent (lon, lat) for the chart under the 7 and 15-day maps
LAY = {
    'port': dict(size=(1080, 1920), head=0.056, map=[0, 0.3355, 1, 0.5677], logo=(0.042, 0.972, 48), osmon=(0.086, 0.972), when=(0.968, 0.979, 0.958), title=(0.5, 0.918, 18),
                 leg=[0.04, 0.2925, 0.92, 0.014], leg_lab=0.279, leg_cap=(0.04, 0.309), leg_right=(0.965, 0.309), chart=[0.075, 0.115, 0.89, 0.14], chart_cap=(0.075, 0.262), day_y=0.098,
                 key=(0.075, 0.0555, 0.0105), footer=(0.5, 0.0085, 'center', 10.5, False), wm=(0.5, 0.62)),
    # 20.12.2026 (the owner): the radar with a meteogram of one city under it — temperature in its classes, rain / snow, clouds, wind, day and night
    'portm': dict(size=(1080, 1920), head=0.056, map=[0, 0.3355, 1, 0.5677], logo=(0.042, 0.972, 48), osmon=(0.086, 0.972), when=(0.968, 0.979, 0.958), title=(0.5, 0.918, 18),
                  leg=[0.04, 0.2925, 0.92, 0.014], leg_lab=0.279, leg_cap=(0.04, 0.309), leg_right=(0.965, 0.309), chart=[0.085, 0.05, 0.88, 0.18], chart_cap=(0.075, 0.262), day_y=0.034,
                  meteo=True, footer=(0.5, 0.0085, 'center', 10.5, False), wm=(0.5, 0.62)),
    'landm': dict(size=(1920, 1080), head=0.068, map=[0, 0.355, 1, 0.56], logo=(0.024, 0.966, 46), osmon=(0.046, 0.966), when=(0.985, 0.976, 0.948), title=(0.5, 0.895, 17),
                  leg=[0.60, 0.322, 0.37, 0.013], leg_lab=0.31, leg_cap=(0.60, 0.338), leg_right=(0.97, 0.338), chart=[0.075, 0.042, 0.9, 0.215], chart_cap=(0.075, 0.262), day_y=0.022,
                  meteo=True, footer=(0.5, 0.004, 'center', 9.5, False), wm=(0.5, 0.62)),
    # 20.12.2026 (the owner): the meteogram on its own (the map is drawn off the frame), landscape and vertical
    'mgh': dict(size=(1920, 1080), head=0.068, map=[3, 3, 0.1, 0.1], logo=(0.024, 0.966, 46), osmon=(0.046, 0.966), when=(0.985, 0.976, 0.948), title=(0.5, 0.895, 17),
                leg=[3, 3, 0.1, 0.01], leg_lab=3, leg_cap=(3, 3), leg_right=(3, 3), chart=[0.085, 0.1, 0.885, 0.74], day_y=0.06, meteo=True, only=True, mfs=1.6,
                footer=(0.5, 0.012, 'center', 11, False), wm=(0.5, 0.5)),
    'mgv': dict(size=(1080, 1920), head=0.056, map=[3, 3, 0.1, 0.1], logo=(0.042, 0.972, 48), osmon=(0.086, 0.972), when=(0.968, 0.979, 0.958), title=(0.5, 0.918, 18),
                leg=[3, 3, 0.1, 0.01], leg_lab=3, leg_cap=(3, 3), leg_right=(3, 3), chart=[0.13, 0.08, 0.83, 0.74], day_y=0.05, meteo=True, only=True, mfs=1.7,
                footer=(0.5, 0.0085, 'center', 10.5, False), wm=(0.5, 0.5)),
    'vert': dict(size=(1080, 1920), head=0.056, map=[0, 0.12, 1, 0.78], strip=[0.04, 0.035, 0.92, 0.045], vleg=[0.02, 0.36, 0.2, 0.40], logo=(0.042, 0.972, 48), osmon=(0.086, 0.972), when=(0.968, 0.979, 0.958), title=(0.5, 0.918, 18),
                 leg=[0.04, 0.068, 0.92, 0.014], leg_lab=0.055, leg_cap=(0.04, 0.085), leg_right=(0.965, 0.085), footer=(0.5, 0.0085, 'center', 10.5, False), wm=(0.5, 0.5)),
    'board': dict(size=(1920, 1080), head=0.062, map=[0.0, 0.0, 0.775, 0.938], logo=(0.022, 0.969, 44), osmon=(0.043, 0.969), when=(0.985, 0.979, 0.951), title=(0.5, 0.895, 17),
                  legbox=True, legw=0.315, strip=[0.012, 0.03, 0.755, 0.06], board=True, px=0.775, wm=(0.35, 0.46), chart=None, leg=[3, 3, 0.1, 0.01], leg_lab=3, leg_cap=(3, 3), leg_right=(3, 3)),   # 21.12.2026: the «board» — the map on the left, the regions on the right (as the fog film)
    'land': dict(size=(1920, 1080), head=0.068, map=[0, 0, 1, 0.932], logo=(0.024, 0.966, 46), osmon=(0.046, 0.966), when=(0.985, 0.976, 0.948), title=(0.5, 0.895, 17),
                 leg=[0.03, 0.062, 0.24, 0.022], leg_lab=0.04, leg_cap=(0.03, 0.098), leg_right=(0.27, 0.098), chart=None, wm=(0.5, 0.46), vleg=[0.008, 0.25, 0.075, 0.56], legbox=(0.014, 0.018, 0.272, 0.118), strip=[0.02, 0.03, 0.96, 0.06]),
}
EXT = (40.0, 90.0, 33.5, 52.0)                       # lon0, lon1, lat0, lat1 — Central Asia (Turkmenistan … Kyrgyzstan, Kazakhstan to Astana)
RES = 0.1                                            # the output grid, degrees (the world: 0.25)
ASPECT = 1 / math.cos(math.radians(45.5))            # the world: plain lon/lat (1.0)
LOFF = 0.28                                          # how far above its dot a city's label sits, degrees
AREA = 'ca'
STEP3 = False   # 20.12.2026 (the owner): every forecast in 3-hour steps — the time label and the numbers jump by 3 h, the map moves smoothly between
CLOUDS = False                                       # the 7-day radar (--clouds): a soft grey veil of the ECMWF total cloud cover under the precipitation
REGION = 'world'                                     # world | europe | asia (the 7-day radar, docs/radar7-prompt.md)
PROJ = None                                          # the world: 'miller' (latitudes spread like on a wall map, the poles not stretched to infinity)


def fy(lat):
    """the map's vertical coordinate: the latitude itself, or Miller's y (in «degrees») for the world"""
    if PROJ != 'miller': return lat
    la = np.radians(np.clip(np.asarray(lat, float), -85, 85)); return np.degrees(1.25 * np.log(np.tan(np.pi / 4 + 0.4 * la)))


def fy_inv(y):
    return np.degrees(2.5 * np.arctan(np.exp(0.8 * np.radians(np.asarray(y, float)))) - 0.625 * np.pi)
WORLD_CITIES = [  # id, ru, uz, en, lon, lat, in the chart (none)
    ('tas', 'Ташкент', 'Toshkent', 'Tashkent', 69.28, 41.31, 0), ('mow', 'Москва', 'Moskva', 'Moscow', 37.62, 55.75, 0), ('lon', 'Лондон', 'London', 'London', -0.13, 51.51, 0),
    ('ist', 'Стамбул', 'Istanbul', 'Istanbul', 28.98, 41.01, 0), ('cai', 'Каир', 'Qohira', 'Cairo', 31.24, 30.04, 0), ('dxb', 'Дубай', 'Dubay', 'Dubai', 55.27, 25.2, 0),
    ('del', 'Дели', 'Dehli', 'Delhi', 77.21, 28.61, 0), ('pek', 'Пекин', 'Pekin', 'Beijing', 116.4, 39.9, 0), ('tyo', 'Токио', 'Tokio', 'Tokyo', 139.69, 35.69, 0),
    ('jkt', 'Джакарта', 'Jakarta', 'Jakarta', 106.85, -6.21, 0), ('syd', 'Сидней', 'Sidney', 'Sydney', 151.21, -33.87, 0), ('nbo', 'Найроби', 'Nayrobi', 'Nairobi', 36.82, -1.29, 0),
    ('jnb', 'Йоханнесбург', 'Yoxannesburg', 'Johannesburg', 28.05, -26.2, 0), ('los', 'Лагос', 'Lagos', 'Lagos', 3.38, 6.52, 0), ('nyc', 'Нью-Йорк', 'Nyu-York', 'New York', -74.0, 40.71, 0),
    ('lax', 'Лос-Анджелес', 'Los-Anjeles', 'Los Angeles', -118.24, 34.05, 0), ('mex', 'Мехико', 'Mexiko', 'Mexico City', -99.13, 19.43, 0), ('sao', 'Сан-Паулу', 'San-Paulu', 'São Paulo', -46.63, -23.55, 0),
    ('bue', 'Буэнос-Айрес', 'Buenos-Ayres', 'Buenos Aires', -58.38, -34.6, 0), ('yak', 'Якутск', 'Yakutsk', 'Yakutsk', 129.73, 62.03, 0), ('anc', 'Анкоридж', 'Ankorij', 'Anchorage', -149.9, 61.22, 0)]
TZ = 5                                               # Asia/Tashkent = UTC+5 (no daylight saving)
SRC = 'ECMWF IFS'
CITIES = [  # id, ru, uz, en, lon, lat, in the chart
    ('tas', 'Ташкент', 'Toshkent', 'Tashkent', 69.28, 41.31, 1), ('smk', 'Самарканд', 'Samarqand', 'Samarkand', 66.96, 39.65, 1), ('nuk', 'Нукус', 'Nukus', 'Nukus', 59.60, 42.46, 1),
    ('alm', 'Алматы', 'Almaty', 'Almaty', 76.95, 43.24, 1), ('bsh', 'Бишкек', 'Bishkek', 'Bishkek', 74.59, 42.87, 1), ('ash', 'Ашхабад', 'Ashxobod', 'Ashgabat', 58.38, 37.95, 1),
    ('dus', 'Душанбе', 'Dushanbe', 'Dushanbe', 68.78, 38.56, 0), ('ast', 'Астана', 'Ostona', 'Astana', 71.45, 51.17, 0), ('aqt', 'Актобе', 'Oqto‘ba', 'Aktobe', 57.17, 50.28, 0),
    ('shy', 'Шымкент', 'Shimkent', 'Shymkent', 69.59, 42.32, 0), ('and', 'Андижан', 'Andijon', 'Andijan', 72.34, 40.78, 0), ('bux', 'Бухара', 'Buxoro', 'Bukhara', 64.42, 39.77, 0),
    ('trm', 'Термез', 'Termiz', 'Termez', 67.28, 37.22, 0), ('urg', 'Ургенч', 'Urganch', 'Urgench', 60.63, 41.55, 0), ('aqa', 'Актау', 'Oqtov', 'Aktau', 51.17, 43.65, 0), ('krg', 'Караганда', 'Qaragandi', 'Karaganda', 73.10, 49.80, 0)]
UZ_IDS = {'tas', 'smk', 'nuk', 'and', 'bux', 'trm', 'urg'}   # Uzbek cities: replaced on the map by the regions' labels at the map edges
# the regions of Uzbekistan: ru, uz, en, lon, lat (a point inside the region), lon, lat of the label (just outside the border, scattered freely around the country)
REGIONS = [  # the label sits close to its region (a short line), clear of the neighbours
    ('Каракалпакстан', 'Qoraqalpog‘iston', 'Karakalpakstan', 59.4, 43.3, 58.6, 44.9), ('Хорезм', 'Xorazm', 'Khorezm', 60.6, 41.5, 57.4, 41.1), ('Бухара', 'Buxoro', 'Bukhara', 64.4, 39.9, 61.6, 39.3),
    ('Навоий', 'Navoiy', 'Navoi', 64.6, 41.6, 62.8, 43.5), ('Джизак', 'Jizzax', 'Jizzakh', 67.9, 40.4, 66.0, 41.95), ('Сырдарья', 'Sirdaryo', 'Syrdarya', 68.8, 40.6, 68.9, 39.55),
    ('г. Ташкент', 'Toshkent sh.', 'Tashkent city', 69.28, 41.31, 67.6, 43.35), ('Ташкентская обл.', 'Toshkent v.', 'Tashkent reg.', 70.0, 41.0, 71.5, 42.45),
    ('Наманган', 'Namangan', 'Namangan', 71.67, 41.0, 74.4, 41.85), ('Андижан', 'Andijon', 'Andijan', 72.34, 40.78, 75.9, 40.75), ('Фергана', 'Farg‘ona', 'Fergana', 71.78, 40.38, 73.9, 39.5),
    ('Кашкадарья', 'Qashqadaryo', 'Kashkadarya', 66.0, 38.9, 63.6, 37.55), ('Самарканд', 'Samarqand', 'Samarkand', 66.9, 39.7, 65.0, 38.45), ('Сурхандарья', 'Surxondaryo', 'Surkhandarya', 67.4, 37.9, 68.6, 36.85)]
CCOL = ['#ffd166', '#06d6a0', '#ef476f', '#8ecae6', '#c77dff', '#f4a261']
WD = {'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'], 'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MONF = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
        'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
        'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
MON = {'ru': ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'], 'uz': ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'], 'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']}
TX = {
    'ru': dict(cold='холодно', hot='жарко', little='слабые', alot='сильные', w='Ветер', wu='Скорость ветра на 10 м, м/с', chart_w='Ветер, м/с', p='Осадки', t='Температура', area='Центральная Азия', h72='72 часа', pu='Сумма за 3 часа, мм', tu='Температура воздуха на 2 м, °C', rain='дождь', snow='снег', model='Прогноз', run='запуск', upd='Обновлено', tz='Asia/Tashkent', now='сейчас', chart_p='Осадки за 3 часа, мм', chart_t='Температура, °C', test='ТЕСТОВЫЕ ДАННЫЕ'),
    'uz': dict(cold='sovuq', hot='issiq', little='kuchsiz', alot='kuchli', w='Shamol', wu='10 m balandlikdagi shamol tezligi, m/s', chart_w='Shamol, m/s', p='Yog‘in', t='Harorat', area='Markaziy Osiyo', h72='72 soat', pu='3 soatlik miqdor, mm', tu='2 m balandlikdagi havo harorati, °C', rain='yomg‘ir', snow='qor', model='Prognoz', run='ishga tushirilgan', upd='Yangilandi', tz='Asia/Tashkent', now='hozir', chart_p='3 soatlik yog‘in, mm', chart_t='Harorat, °C', test='SINOV MA’LUMOTLARI'),
    'en': dict(cold='cold', hot='hot', little='light', alot='heavy', w='Wind', wu='Wind speed at 10 m, m/s', chart_w='Wind, m/s', p='Precipitation', t='Temperature', area='Central Asia', h72='72 hours', pu='3-hour total, mm', tu='Air temperature at 2 m, °C', rain='rain', snow='snow', model='Forecast', run='run', upd='Updated', tz='Asia/Tashkent', now='now', chart_p='3-hour precipitation, mm', chart_t='Temperature, °C', test='TEST DATA')}

# ---- palettes ----
P_LEV = [0.1, 0.3, 0.6, 1, 2, 3, 5, 8, 12, 20, 30]
RAIN_C = ['#7fc4ff55', '#4aa3ff99', '#2f7de0cc', '#18b6b0dd', '#3fd06fee', '#c6e03aff', '#ffc02bff', '#ff8a1fff', '#f0452bff', '#d11a6aff']
SNOW_C = ['#e9d8ff66', '#d2b7ff99', '#b895f5cc', '#9a72eadd', '#7d53d9ee', '#6535c0ff', '#4f2398ff', '#3d1777ff', '#2c0f57ff', '#1e0a3dff']
T_STOPS = [(-30, '#3b1f7a'), (-20, '#4a3fc0'), (-10, '#2f7fe0'), (-4, '#62c3f0'), (0, '#e8f6ff'), (4, '#bfe8a0'), (10, '#f4e46a'), (18, '#f7a23c'), (26, '#ee5a2a'), (34, '#c4182e'), (42, '#7a0c2b')]
T_CMAP = LinearSegmentedColormap.from_list('t', [((v + 30) / 72, c) for v, c in T_STOPS]); T_MIN, T_MAX = -30.0, 42.0


W_LEV = [0, 2, 4, 6, 8, 10, 12, 15, 18, 22, 26]   # wind speed classes, m/s (the map and the legend use the very same colours)
W_C = ['#eef3f8', '#cfe8f7', '#9ed3ef', '#63b7e2', '#3fa08f', '#8cc63f', '#f2d23f', '#f5933a', '#e0463b', '#a8235c', '#5e1a6e']
W_CMAP = LinearSegmentedColormap.from_list('w', [(v / 26, c) for v, c in zip(W_LEV, W_C)]); W_MAX = 26.0  # smooth colours, the class edges drawn as lines
TE = list(range(-32, 45, 4))                         # the world: temperature classes of 4 °C (the map and the legend use the very same colours)
def t_classes():
    c = [(-34 - T_MIN) / (T_MAX - T_MIN)] + [((a + b) / 2 - T_MIN) / (T_MAX - T_MIN) for a, b in zip(TE[:-1], TE[1:])] + [(46 - T_MIN) / (T_MAX - T_MIN)]
    return np.array([T_CMAP(float(min(max(x, 0.0), 1.0))) for x in c], np.float32)


def _p_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list('p', [(0, '#a3243a'), (0.25, '#f08a7e'), (0.47, '#f6efe9'), (0.5, '#f4f4f2'), (0.55, '#e3ecf8'), (0.78, '#7fa7e6'), (1, '#203f9c')])


P_CMAP = _p_cmap()


def pressure_tracks(d, h0, n):
    """the centres of the cyclones (≤ 1008 hPa) and anticyclones (≥ 1025 hPa) every 3 h, linked into paths by the nearest next centre"""
    from scipy.ndimage import minimum_filter, maximum_filter
    pts = []
    for h in np.arange(0, n + 0.01, 3.0):
        P = gaussian_filter(d.pres(h0 + h), 1.8); w = int(round(8 / RES)) | 1; out = []
        for kind, f, ok in (('L', minimum_filter, lambda v: v <= 1008), ('H', maximum_filter, lambda v: v >= 1025)):
            e = (P == f(P, size=w, mode='nearest')); ys, xs = np.nonzero(e)
            for y, x in zip(ys, xs):
                if 2 < y < P.shape[0] - 3 and 2 < x < P.shape[1] - 3 and ok(P[y, x]): out.append((kind, float(P[y, x]), float(d.lon[x]), float(d.lat[y])))
        out.sort(key=lambda c: -abs(c[1] - 1013)); keep = []   # one centre per 12° (the strongest)
        for c in out:
            if all(k[0] != c[0] or math.hypot((c[2] - k[2]) * math.cos(math.radians(c[3])), c[3] - k[3]) > 12 for k in keep): keep.append(c)
        pts.append((h, keep))
    tracks = []
    for h, out in pts:
        used = set()
        for tr in tracks:
            if tr['end'] != h - 3: continue
            k0, p0, lo0, la0 = tr['pts'][-1][1:]
            best = min(((math.hypot((c[2] - lo0) * math.cos(math.radians(la0)), c[3] - la0), i) for i, c in enumerate(out) if c[0] == k0 and i not in used), default=None)
            if best and best[0] <= 6.0: i = best[1]; used.add(i); tr['pts'].append((h,) + out[i]); tr['end'] = h
        for i, c in enumerate(out):
            if i not in used: tracks.append(dict(end=h, pts=[(h,) + c]))
    return [t for t in tracks if len(t['pts']) >= 4]


from matplotlib.path import Path as _MP
BOLT = _MP([(0.2, 1.0), (-0.55, -0.05), (-0.05, -0.05), (-0.35, -1.0), (0.6, 0.2), (0.08, 0.2), (0.55, 1.0), (0.2, 1.0)], closed=True)  # ⚡ (as in prob15_video)


def mm_cells(F, x0, w, y, h, cols, fs=8.5, z=12):
    """the millimetres written inside every class cell of a rain or snow bar (21.12.2026, the owner: «в легенде пропиши миллиметры дождя и снега»)"""
    n = len(P_LEV) - 1; bw = w / n; f = lambda v: f'{v:g}'.replace('.', ',')
    for i in range(n):
        c = np.array(matplotlib.colors.to_rgb(cols[min(i, len(cols) - 1)][:3] if not isinstance(cols[0], str) else cols[min(i, len(cols) - 1)][:7]))
        ink = '#ffffff' if (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) < 0.55 else '#14233a'
        F.text(x0 + (i + 0.5) * bw, y + h / 2, f"{f(P_LEV[i])}–{f(P_LEV[i + 1])}", fontsize=fs, color=ink, ha='center', va='center', zorder=z, fontweight='bold')


def t_steps_cmap():  # the legend of 4 °C classes as one bar: the very same steps as on the map
    from matplotlib.colors import ListedColormap
    C = t_classes(); v = np.linspace(T_MIN, T_MAX, 288); return ListedColormap([tuple(C[np.digitize(x, TE)][:3]) for x in v])


def rgba(c):
    c = c.lstrip('#'); c = c + 'ff' if len(c) == 6 else c; return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4, 6))
W_L = np.array([rgba(c) for c in W_C], np.float32); RAIN_L = np.array([rgba(c) for c in RAIN_C]); SNOW_L = np.array([rgba(c) for c in SNOW_C])
CLOUD_RGB = rgba('#8a97a8')[:3]


# ---- data ----
class Data:
    """fields on the radar grid (EXT at ~0.1°): hourly precipitation rate (mm/h) and temperature, both interpolated in time from the model steps."""
    def __init__(self, run, tsteps, T, psteps, pwin, rate, lon, lat, synthetic=False):
        self.run, self.synthetic = run, synthetic; self.lon, self.lat = lon, lat
        self.tsteps, self.T, self.psteps, self.pwin, self.rate = tsteps, T, psteps, pwin, rate; self.U = self.V = None; self.C = None; self.Y = None

    def temp(self, h):  # h: hours after the run
        s = self.tsteps; i = int(np.clip(np.searchsorted(s, h, side='right') - 1, 0, len(s) - 2)); w = float(np.clip((h - s[i]) / (s[i + 1] - s[i]), 0, 1)); return self.T[i] * (1 - w) + self.T[i + 1] * w

    def cloud(self, h):  # total cloud cover, %, linear in time
        s = self.tsteps; i = int(np.clip(np.searchsorted(s, h, side='right') - 1, 0, len(s) - 2)); w = float(np.clip((h - s[i]) / (s[i + 1] - s[i]), 0, 1)); return self.C[i] * (1 - w) + self.C[i + 1] * w

    def snowy(self, h, T):  # where it falls as snow: the ECMWF precipitation type (snow, wet snow, ice pellets) at the nearest step, else 2 m T < 0.5 °C
        if self.Y is None: return T < 0.5
        s = np.array(self.tsteps, float); i = int(np.argmin(np.abs(s - h))); y = self.Y[i]; return np.where(y > 0, np.isin(y, (5, 6, 8)), T < 0.5)

    def wind(self, h):  # (u, v) at 10 m, m/s, linear in time like the temperature
        s = self.tsteps; i = int(np.clip(np.searchsorted(s, h, side='right') - 1, 0, len(s) - 2)); w = float(np.clip((h - s[i]) / (s[i + 1] - s[i]), 0, 1))
        return self.U[i] * (1 - w) + self.U[i + 1] * w, self.V[i] * (1 - w) + self.V[i + 1] * w

    def cape(self, h):  # the convective energy (ECMWF MUCAPE, J/kg) at the nearest step — the thunderstorms
        K = getattr(self, 'K', None)
        if K is None: return None
        return K[int(np.clip(np.abs(np.asarray(self.tsteps) - h).argmin(), 0, len(K) - 1))]

    def pres(self, h):  # mean sea-level pressure, hPa, linear in time (20.12.2026: the cyclones and anticyclones video)
        P = getattr(self, 'P', None)
        if P is None: return None
        i = int(np.clip(np.searchsorted(self.tsteps, h) - 1, 0, len(self.tsteps) - 2)); a, b = self.tsteps[i], self.tsteps[i + 1]; w = float(np.clip((h - a) / max(1, b - a), 0, 1))
        return P[i] * (1 - w) + P[i + 1] * w

    def prate(self, h):  # mm/h: linear between the centres of the windows
        c = np.array(self.psteps, float) - np.array(self.pwin, float) / 2; i = int(np.clip(np.searchsorted(c, h, side='right') - 1, 0, len(c) - 2)); w = float(np.clip((h - c[i]) / (c[i + 1] - c[i]), 0, 1))
        return self.rate[i] * (1 - w) + self.rate[i + 1] * w


def crop_idx(lon0, lat0, d, Wn, Hn, ext, pad=1.0):
    x0 = int(math.floor((ext[0] - pad - lon0) / d)); x1 = int(math.ceil((ext[1] + pad - lon0) / d)); y0 = int(math.floor((lat0 - (ext[3] + pad)) / d)); y1 = int(math.ceil((lat0 - (ext[2] - pad)) / d))
    return max(0, x0), min(Wn, x1 + 1), max(0, y0), min(Hn, y1 + 1)


def up(a, f, order=3):  # smooth enlarging of a coarse model grid
    return zoom(a, f, order=order, mode='nearest')


def load_real(prob_npz, wx_npz):
    P = np.load(prob_npz, allow_pickle=True); X = np.load(wx_npz, allow_pickle=True)
    run = dt.datetime.strptime(str(P['run']), '%Y-%m-%dT%H:00:00Z').replace(tzinfo=dt.timezone.utc)
    g = P['grid'].item(); x0, x1, y0, y1 = crop_idx(g['lon0'], g['lat0'], g['d'], g['W'], g['H'], EXT)
    steps = [int(s) for s in P['steps']]; wins = [int(w) for w in P['win']]; amt = P['amt'][:, y0:y1, x0:x1].astype(np.float32)
    mm = np.expm1(amt / 40.0); mm = np.where(amt <= 0, 0.0, mm); rate = mm / np.array(wins, np.float32)[:, None, None]   # mm per hour inside each window
    gw = X['grid'].item(); a0, a1, b0, b1 = crop_idx(gw['lon0'], gw['lat0'], gw['d'], gw['W'], gw['H'], EXT)
    ts = [int(s) for s in X['steps']]; T = X['T'][:, b0:b1, a0:a1].astype(np.float32)
    # one common output grid ~0.1°: bilinear/cubic from the two source grids, in lon/lat
    lon = np.arange(EXT[0], EXT[1] + 1e-6, RES); lat = np.arange(EXT[3], EXT[2] - 1e-6, -RES); LO, LA = np.meshgrid(lon, lat)
    def sample(arr, lon0, lat0, d, xo, yo, order):
        cx = (LO - (lon0 + xo * d)) / d; cy = ((lat0 - yo * d) - LA) / d
        return np.stack([map_coordinates(a, [cy, cx], order=order, mode='nearest') for a in arr]).astype(np.float32)
    Tg = sample(T, gw['lon0'], gw['lat0'], gw['d'], a0, b0, 3); Rg = np.clip(sample(rate, g['lon0'], g['lat0'], g['d'], x0, y0, 1), 0, None)
    D = Data(run, ts, Tg, steps, wins, Rg, lon, lat)
    if CLOUDS and 'C' in X.files: D.C = np.clip(sample(X['C'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 1), 0, 100)
    if 'Y' in X.files: D.Y = sample(X['Y'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 0).astype(np.uint8)
    if 'P' in X.files: D.P = sample(X['P'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 1)
    if 'K' in X.files: D.K = sample(X['K'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 1)
    if 'U' in X.files and 'V' in X.files:
        D.U = sample(X['U'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 1); D.V = sample(X['V'][:, b0:b1, a0:a1].astype(np.float32), gw['lon0'], gw['lat0'], gw['d'], a0, b0, 1)
    return D


def synth(run=None):
    """synthetic fields in the same shape: a rain/snow band moving east across the region, a temperature gradient with a daily cycle. For tests and previews only."""
    run = run or dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0, hour=0)
    lon = np.arange(EXT[0], EXT[1] + 1e-6, RES); lat = np.arange(EXT[3], EXT[2] - 1e-6, -RES); LO, LA = np.meshgrid(lon, lat); steps = list(range(0, 97, 3)); rng = np.random.RandomState(4)
    base = ndimage_noise(rng, LO.shape)
    T = np.stack([(14 - (LA - 33.5) * 0.9 - np.clip((LO - 72) * 0.5, 0, 6) + 4 * np.sin(2 * np.pi * ((s + (LO - 60) / 15 * 1.0) - 9) / 24) - s * 0.03 - 3 * base).astype(np.float32) for s in steps])
    psteps = list(range(3, 97, 3)); pw = [3] * len(psteps); R = []
    for s in psteps:
        cx = 52 + s * 0.30; band = np.exp(-(((LO - cx) / 3.5) ** 2 + ((LA - (44 + 0.08 * (LO - 60))) / 5.5) ** 2)); cell = np.exp(-(((LO - (cx - 5)) / 2) ** 2 + ((LA - 47) / 2) ** 2)) * 1.5
        R.append(np.clip((band * 1.6 + cell) * (0.5 + base) * 2.0 - 0.15, 0, None).astype(np.float32) / 3)
    D = Data(run, steps, T, psteps, pw, np.stack(R), lon, lat, synthetic=True)
    LO, LA = np.meshgrid(lon, lat)   # a test pressure: a high drifting east-south-east, a low drifting north-east
    D.P = np.stack([(1013 + 34 * np.exp(-(((LO - 55 - s_ * 0.12) / 14) ** 2 + ((LA - 50 + s_ * 0.03) / 9) ** 2)) - 26 * np.exp(-(((LO - 20 - s_ * 0.2) / 10) ** 2 + ((LA - 58 - s_ * 0.02) / 7) ** 2))).astype(np.float32) for s_ in steps])
    if CLOUDS: D.C = np.stack([np.clip(110 * np.exp(-(((LO - (52 + s * 0.3)) / 9) ** 2 + ((LA - 45) / 9) ** 2)) + 60 * base - 20, 0, 100).astype(np.float32) for s in steps])
    D.U = np.stack([(6 + 5 * np.sin((LA - 40) / 3 + s / 12) + 3 * base).astype(np.float32) for s in steps]); D.V = np.stack([(2 * np.cos((LO - 60) / 6 - s / 10)).astype(np.float32) for s in steps])
    return D


def ndimage_noise(rng, shape):
    from scipy.ndimage import gaussian_filter
    n = gaussian_filter(rng.rand(*shape), 14); n = (n - n.min()) / (n.max() - n.min()); return n


# ---- geography ----
def rings_in_ext(pad=3):
    W = json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']; out = []
    for c in W.values():
        for r in c['rings']:
            a = np.asarray(r, float)
            if len(a) > 1 and a[:, 0].max() >= EXT[0] - pad and a[:, 0].min() <= EXT[1] + pad and a[:, 1].max() >= EXT[2] - pad and a[:, 1].min() <= EXT[3] + pad: out.append(a)
    UZ = [np.asarray(r, float) for r in json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']['UZ']['rings']]
    WAT = json.load(open(ROOT / 'prob' / 'geo_water.json')); sea = [np.asarray(r, float) for r in WAT['ocean']] + [np.asarray(l['r'], float) for l in WAT['lakes']]
    sea = [a for a in sea if len(a) > 2 and a[:, 0].max() >= EXT[0] - 2 and a[:, 0].min() <= EXT[1] + 2 and a[:, 1].max() >= EXT[2] - 2 and a[:, 1].min() <= EXT[3] + 2]
    return out, UZ, sea


def patch(a, **kw):
    n = len(a); return PathPatch(MPath(a, [MPath.MOVETO] + [MPath.LINETO] * (n - 2) + [MPath.CLOSEPOLY]), **kw)


# ---- the analysis (a short comment under the video): the 14 regions of Uzbekistan over the same 72 hours ----
AN = {
    'ru': dict(none='Существенных осадков в областях Узбекистана не ожидается.', most='Больше всего за 72 ч', wet='Осадки от 1 мм: {n} из 14 областей.', snow='Возможен снег: {l}.', wetday='Самый влажный день: {d}.', mm='мм',
               night='ночью', day='днём', frost='Заморозки (ниже 0°): {n} из 14 областей, холоднее всего: {r} ({v}°).', nofrost='Заморозков по областям не ожидается.', warm='Теплее всего: {r} ({v}°).',
               up='Потепление: к концу периода в среднем на {d}° теплее.', down='Похолодание: к концу периода в среднем на {d}° холоднее.', flat='Резких изменений температуры не ожидается.', rng='от {a} до {b}°'),
    'uz': dict(none='Oʻzbekiston viloyatlarida sezilarli yogʻin kutilmayapti.', most='72 soatda eng koʻp', wet='1 mm dan ortiq yogʻin: 14 viloyatdan {n} tasida.', snow='Qor yogʻishi mumkin: {l}.', wetday='Eng nam kun: {d}.', mm='mm',
               night='tunda', day='kunduzi', frost='Sovuq (0° dan past): 14 viloyatdan {n} tasida, eng sovuq: {r} ({v}°).', nofrost='Viloyatlarda sovuq kutilmayapti.', warm='Eng iliq: {r} ({v}°).',
               up='Isish: davr oxiriga oʻrtacha {d}° iliqroq.', down='Sovish: davr oxiriga oʻrtacha {d}° sovuqroq.', flat='Haroratda keskin oʻzgarish kutilmayapti.', rng='{a}° dan {b}° gacha'),
    'en': dict(none='No significant precipitation is expected in the regions of Uzbekistan.', most='Most over 72 h', wet='1 mm or more: {n} of 14 regions.', snow='Snow possible: {l}.', wetday='Wettest day: {d}.', mm='mm',
               night='night', day='day', frost='Frost (below 0°): {n} of 14 regions, coldest: {r} ({v}°).', nofrost='No frost expected in the regions.', warm='Warmest: {r} ({v}°).',
               up='Warming: on average {d}° warmer by the end of the period.', down='Cooling: on average {d}° colder by the end of the period.', flat='No sharp temperature changes expected.', rng='{a} to {b}°')}


AW = {
    'ru': dict(hot='Жарче всего: {c} (до {v}°).', cold='Холоднее всего: {c} (до {v}°).', wet='Больше всего осадков за 72 ч: {l}.', snow='Снег: {l}.', dry='Без заметных осадков: {l}.', tas='Ташкент: от {a}° до {b}°.', mm='мм'),
    'uz': dict(hot='Eng issiq: {c} ({v}° gacha).', cold='Eng sovuq: {c} ({v}° gacha).', wet='72 soatda eng koʻp yogʻin: {l}.', snow='Qor: {l}.', dry='Sezilarli yogʻinsiz: {l}.', tas='Toshkent: {a}° dan {b}° gacha.', mm='mm'),
    'en': dict(hot='Hottest: {c} (up to {v}°).', cold='Coldest: {c} (down to {v}°).', wet='Most precipitation over 72 h: {l}.', snow='Snow: {l}.', dry='No notable precipitation: {l}.', tas='Tashkent: {a}° to {b}°.', mm='mm')}


def analyse_world(data, start, n):
    hs = np.arange(0, n + 1); C = CITIES; P = np.zeros((len(hs), len(C))); T = np.zeros_like(P)
    for i, h in enumerate(hs):
        a, b = data.prate(start + h), data.temp(start + h)
        for k, c in enumerate(C):
            x = (c[4] - data.lon[0]) / RES; y = (data.lat[0] - c[5]) / RES
            P[i, k] = float(map_coordinates(a, [[y], [x]], order=1, mode='nearest')[0]); T[i, k] = float(map_coordinates(b, [[y], [x]], order=1, mode='nearest')[0])
    tot = P[:-1].sum(axis=0); mx = T.max(axis=0); mn = T.min(axis=0); f = lambda v: f'{v:+.0f}'.replace('+0', '0').replace('-0', '0') if abs(v) >= 0.5 else '0'; out = {}
    for L in ('ru', 'uz', 'en'):
        A, li = AW[L], 1 + ['ru', 'uz', 'en'].index(L); nm = [c[li] for c in C]
        top = [k for k in np.argsort(-tot)[:3] if tot[k] >= 1]
        sn = [nm[k] for k in np.argsort(-tot) if tot[k] >= 1 and (T[:, k][P[:, k] > 0.1].mean() if (P[:, k] > 0.1).any() else 9) < 0.5][:3]
        kh, kc = int(np.argmax(mx)), int(np.argmin(mn))
        tp = '\n'.join([A['wet'].format(l=', '.join(f"{nm[k]} {tot[k]:.0f} {A['mm']}" for k in top))] if top else [] + ([A['snow'].format(l=', '.join(sn))] if sn else []))
        if sn and top: tp += '\n' + A['snow'].format(l=', '.join(sn))
        tt = '\n'.join([A['hot'].format(c=nm[kh], v=f(mx[kh])), A['cold'].format(c=nm[kc], v=f(mn[kc])), A['tas'].format(a=f(mn[0]), b=f(mx[0]))])
        out[L] = {'p': tp or A['dry'].format(l=', '.join(nm[:3])), 't': tt}
    return out


# ---- cyclones and anticyclones (the world): the centres of low and high sea-level pressure, followed step by step through the 72 hours ----
# region: lon0, lon1, lat0, lat1, then per language: (where it is — «…dagi»/«над …», towards — «… tomon»/«к …», of — genitive)
BOXES = [
    ((45, 90, 30, 50), {'uz': ('Markaziy Osiyo ustidagi', 'Markaziy Osiyo tomon', 'Markaziy Osiyoning'), 'ru': ('над Центральной Азией', 'к Центральной Азии', 'Центральной Азии'), 'en': ('over Central Asia', 'towards Central Asia', 'Central Asia')}),
    ((60, 140, 50, 80), {'uz': ('Sibir ustidagi', 'Sibir tomon', 'Sibirning'), 'ru': ('над Сибирью', 'к Сибири', 'Сибири'), 'en': ('over Siberia', 'towards Siberia', 'Siberia')}),
    ((90, 135, 30, 50), {'uz': ('Mo‘g‘uliston va Xitoy ustidagi', 'Mo‘g‘uliston va Xitoy tomon', 'Mo‘g‘uliston va Xitoyning'), 'ru': ('над Монголией и Китаем', 'к Монголии и Китаю', 'Монголии и Китая'), 'en': ('over Mongolia and China', 'towards Mongolia and China', 'Mongolia and China')}),
    ((-10, 45, 35, 75), {'uz': ('Yevropa ustidagi', 'Yevropa tomon', 'Yevropaning'), 'ru': ('над Европой', 'к Европе', 'Европы'), 'en': ('over Europe', 'towards Europe', 'Europe')}),
    ((-65, -10, 35, 75), {'uz': ('Shimoliy Atlantikadagi', 'Shimoliy Atlantika tomon', 'Shimoliy Atlantikaning'), 'ru': ('над Северной Атлантикой', 'к Северной Атлантике', 'Северной Атлантики'), 'en': ('over the North Atlantic', 'towards the North Atlantic', 'the North Atlantic')}),
    ((25, 60, 12, 35), {'uz': ('Yaqin Sharq ustidagi', 'Yaqin Sharq tomon', 'Yaqin Sharqning'), 'ru': ('над Ближним Востоком', 'к Ближнему Востоку', 'Ближнего Востока'), 'en': ('over the Middle East', 'towards the Middle East', 'the Middle East')}),
    ((135, 235, 25, 65), {'uz': ('Tinch okeanining shimoliy qismidagi', 'Tinch okeanining shimoliy qismi tomon', 'Tinch okeanining shimoliy qismining'), 'ru': ('над северной частью Тихого океана', 'к северной части Тихого океана', 'северной части Тихого океана'), 'en': ('over the North Pacific', 'towards the North Pacific', 'the North Pacific')}),
    ((-125, -60, 25, 75), {'uz': ('Shimoliy Amerika ustidagi', 'Shimoliy Amerika tomon', 'Shimoliy Amerikaning'), 'ru': ('над Северной Америкой', 'к Северной Америке', 'Северной Америки'), 'en': ('over North America', 'towards North America', 'North America')}),
    ((-180, 180, 65, 90), {'uz': ('Arktikadagi', 'Arktika tomon', 'Arktikaning'), 'ru': ('над Арктикой', 'к Арктике', 'Арктики'), 'en': ('over the Arctic', 'towards the Arctic', 'the Arctic')}),
    ((-180, 180, -90, -35), {'uz': ('Janubiy okeandagi', 'Janubiy okean tomon', 'Janubiy okeanning'), 'ru': ('над Южным океаном', 'к Южному океану', 'Южного океана'), 'en': ('over the Southern Ocean', 'towards the Southern Ocean', 'the Southern Ocean')})]
DIRS = {'uz': {'E': 'sharqqa', 'W': 'g‘arbga', 'N': 'shimolga', 'S': 'janubga', 'NE': 'shimoli-sharqqa', 'NW': 'shimoli-g‘arbga', 'SE': 'janubi-sharqqa', 'SW': 'janubi-g‘arbga'},
        'ru': {'E': 'на восток', 'W': 'на запад', 'N': 'на север', 'S': 'на юг', 'NE': 'на северо-восток', 'NW': 'на северо-запад', 'SE': 'на юго-восток', 'SW': 'на юго-запад'},
        'en': {'E': 'east', 'W': 'west', 'N': 'north', 'S': 'south', 'NE': 'north-east', 'NW': 'north-west', 'SE': 'south-east', 'SW': 'south-west'}}
CYH = {'uz': 'Siklon va antisiklonlar · 72 soat', 'ru': 'Циклоны и антициклоны · 72 часа', 'en': 'Cyclones and anticyclones · 72 hours'}


def _box(lo, la):
    lo = ((lo + 180) % 360) - 180
    for (a, b, c, d), nm in BOXES:
        for lo_ in (lo, lo + 360):
            if a <= lo_ <= b and c <= la <= d: return nm
    return None


def _centres(P, lon0, lat0, d, kind, strict=True):
    from scipy.ndimage import minimum_filter, maximum_filter, gaussian_filter
    sm = gaussian_filter(np.nan_to_num(P, nan=1013.0), 2, mode='wrap'); w = int(round(14 / d)) | 1
    ext = (sm == (minimum_filter if kind == 'low' else maximum_filter)(sm, size=w, mode='wrap'))
    if strict: ext &= (sm <= 1000) if kind == 'low' else (sm >= 1030)
    ys, xs = np.nonzero(ext); out = []
    for y, x in zip(ys, xs):
        la = lat0 - y * d; lo = lon0 + x * d
        if 20 <= abs(la) <= 80: out.append((float(sm[y, x]), float(lo), float(la)))
    out.sort(key=lambda c: c[0] if kind == 'low' else -c[0]); return out


def _dlon(a, b): return ((b - a + 180) % 360) - 180


def cyclones(wx_npz, run_h0, hours, run_dt=None):
    """{lang: text}: the main systems, each followed through every model step (the date line handled by unwrapping), the pressure at the start and at the end"""
    X = np.load(wx_npz, allow_pickle=True)
    if 'P' not in X.files: return None
    g = X['grid'].item(); st = [int(s) for s in X['steps']]; P = X['P'].astype(np.float32)
    ii = [i for i, s_ in enumerate(st) if run_h0 <= s_ <= run_h0 + hours]
    if len(ii) < 2: return None
    from scipy.ndimage import gaussian_filter
    _sm = {}; _cand = {}
    def SM(i):
        if i not in _sm: _sm[i] = gaussian_filter(np.nan_to_num(P[i], nan=1013.0), 1.5 / g['d'], mode='wrap')  # 1.5° whatever the grid
        return _sm[i]
    sysl = []
    for kind in ('low', 'high'):
        a = [c for c in _centres(P[ii[0]], g['lon0'], g['lat0'], g['d'], kind) if _box(c[1], c[2])]
        a = [c for c in a if c[2] > 0][:2] or a[:1]
        for p0, lo0, la0 in a:
            track = [(st[ii[0]], p0, lo0, la0)]; lo_u = lo0
            for i in ii[1:]:  # the next position: among the local extremes of the smoothed field (7° window) the nearest one with a pressure that follows on; lost only when none is within reach
                dt_h = st[i] - track[-1][0]; lim = max(9.0, 3.0 * dt_h) if kind == 'low' else max(12.0, 3.5 * dt_h); key = (i, kind)  # a broad high's top wanders more from step to step
                if key not in _cand:
                    from scipy.ndimage import minimum_filter, maximum_filter
                    sm = SM(i); w = int(round(7 / g['d'])) | 1; e = sm == (minimum_filter if kind == 'low' else maximum_filter)(sm, size=w, mode='wrap'); ys, xs = np.nonzero(e)
                    _cand[key] = [(float(sm[y, x]), float(((g['lon0'] + x * g['d'] + 180) % 360) - 180), float(g['lat0'] - y * g['d'])) for y, x in zip(ys, xs) if 15 <= abs(g['lat0'] - y * g['d']) <= 85]
                pl, plo, pla = track[-1][1], track[-1][2], track[-1][3]
                dist = lambda c: math.hypot(_dlon(plo, c[1]) * math.cos(math.radians(pla)), c[2] - pla)
                near = [c for c in _cand[key] if dist(c) <= lim]
                if not near: break
                best = min(near, key=lambda c: dist(c) + 0.5 * abs(c[0] - pl))
                lo_u += _dlon(plo, best[1]); track.append((st[i], best[0], best[1], best[2]))
            sysl.append(dict(kind=kind, track=track, full=track[-1][0] >= st[ii[-1]], lo_end_u=lo_u))
    # two systems in one region: told apart by their starting longitude (west / east) when they are ≥ 10° apart, else «the second»
    for s_ in sysl: s_['box'] = _box(s_['track'][0][2], s_['track'][0][3])
    for s_ in sysl:  # lost: merged into another tracked system of the same kind that is near at that moment?
        s_['into'] = None
        if s_['full']: continue
        h, lo, la = s_['track'][-1][0], s_['track'][-1][2], s_['track'][-1][3]
        for o in sysl:
            if o is s_ or o['kind'] != s_['kind']: continue
            q = [t for t in o['track'] if t[0] >= h]
            if q and math.hypot(_dlon(lo, q[0][2]) * math.cos(math.radians(la)), q[0][3] - la) <= 15: s_['into'] = o; break
    for s_ in sysl:
        mates = [o for o in sysl if o is not s_ and o['kind'] == s_['kind'] and o['box'] is s_['box']]
        s_['part'] = None
        if mates:
            d = _dlon(mates[0]['track'][0][2], s_['track'][0][2])
            s_['part'] = 'W' if d <= -10 else 'E' if d >= 10 else ('2' if sysl.index(s_) > sysl.index(mates[0]) else None)
    def when(h, L):
        if not run_dt: return ''
        t = run_dt + dt.timedelta(hours=h + TZ); return f"{t.day:02d}.{t.month:02d} {t.hour:02d}:00"
    out = {}; short = {}
    for L in ('uz', 'ru', 'en'):
        paras = []; sl = []
        for s_ in sysl:
            tr = s_['track']; p0, p1 = tr[0][1], tr[-1][1]; lo0, la0 = tr[0][2], tr[0][3]; dx = s_['lo_end_u'] - lo0; dy = tr[-1][3] - la0; B = s_['box'][L]; low = s_['kind'] == 'low'
            if s_['part'] in ('W', 'E'):
                where = {'uz': f"{B[2]} {'g‘arbidagi' if s_['part'] == 'W' else 'sharqidagi'}", 'ru': f"на {'западе' if s_['part'] == 'W' else 'востоке'} {B[2]}", 'en': f"in the {'west' if s_['part'] == 'W' else 'east'} of {B[2]}"}[L]
            else: where = B[0]
            second = s_['part'] == '2'
            moved = math.hypot(dx * math.cos(math.radians(la0)), dy) >= 4
            dk = ['E', 'NE', 'N', 'NW', 'W', 'SW', 'S', 'SE'][int(((math.degrees(math.atan2(dy, dx * math.cos(math.radians(la0)))) % 360 + 22.5) % 360) // 45)] if moved else None
            eb = _box(tr[-1][2], tr[-1][3]); to = eb[L][1] if (moved and eb and eb is not s_['box']) else None
            dp = round(p1) - round(p0); inter = [t[1] for t in tr]; steady = max(inter) - min(inter) <= 2
            trend = (('chuqurlashadi' if dp <= -2 else 'zaiflashadi' if dp >= 2 else None) if low else ('kuchayadi' if dp >= 2 else 'zaiflashadi' if dp <= -2 else None)) if L == 'uz' else \
                    (('углубляется' if dp <= -2 else 'ослабевает' if dp >= 2 else None) if low else ('усиливается' if dp >= 2 else 'ослабевает' if dp <= -2 else None)) if L == 'ru' else \
                    (('deepens' if dp <= -2 else 'weakens' if dp >= 2 else None) if low else ('strengthens' if dp >= 2 else 'weakens' if dp <= -2 else None))
            em = '🌀' if low else '🔵'
            if L == 'uz':
                who = f"{where} {'ikkinchi ' if second else ''}{'siklon' if low else 'antisiklon'}"
                mv = (f"{DIRS[L][dk]}{', ' + to if to else ''} siljib" if moved else 'deyarli joyida qolib') if trend else (f"{DIRS[L][dk]}{', ' + to if to else ''} siljiydi" if moved else 'deyarli joyida qoladi')
                s1 = f"{who} {mv}{', ' + trend if trend else ''}."
                if not s_['full']: s1 = f"{who} {DIRS[L][dk] + (', ' + to if to else '') + ' siljib, ' if moved else ''}" + (f"{when(tr[-1][0], L)} atrofida {s_['into']['box'][L][0]} {'siklon' if low else 'antisiklon'} bilan qo‘shilib ketadi." if s_['into'] else f"{when(tr[-1][0], L)} gacha kuzatiladi, so‘ng yemiriladi.")
                lab = 'Markaziy bosim'; end = '' if s_['full'] else f" ({when(tr[-1][0], L)} holatiga ko‘ra)"
                s2 = (f"{lab} {round(p0)} gPa dan {round(p1)} gPa gacha {'ko‘tariladi' if dp > 0 else 'pasayadi'}{end}." if dp else
                      (f"{lab} {round(p0)} gPa atrofida saqlanadi." if steady else f"{lab} davr boshida ham, oxirida ham {round(p0)} gPa bo‘ladi."))
            elif L == 'ru':
                who = f"{'Второй ' if second else ''}{'циклон' if low else 'антициклон'} {where}"; who = who[0].upper() + who[1:]
                mv = f"смещается {DIRS[L][dk]}{', ' + to if to else ''}" if moved else 'остаётся почти на месте'
                s1 = f"{who} {mv}{' и ' + trend if trend else ''}." if s_['full'] else (f"{who} {mv + ' и ' if moved else ''}около {when(tr[-1][0], L)} сливается с {'циклоном' if low else 'антициклоном'} {s_['into']['box'][L][0]}." if s_['into'] else f"{who} {mv + ', ' if moved else ''}прослеживается до {when(tr[-1][0], L)}, затем разрушается.")
                end = '' if s_['full'] else f" (на {when(tr[-1][0], L)})"
                s2 = (f"Давление в центре {'повышается' if dp > 0 else 'понижается'} с {round(p0)} до {round(p1)} гПа{end}." if dp else
                      (f"Давление в центре держится около {round(p0)} гПа." if steady else f"Давление в центре в начале и в конце периода — {round(p0)} гПа."))
            else:
                who = f"{'The second ' if second else 'The '}{'cyclone' if low else 'anticyclone'} {where}"
                mv = f"moves {DIRS[L][dk]}{', ' + to if to else ''}" if moved else 'stays nearly in place'
                s1 = f"{who} {mv}{' and ' + trend if trend else ''}." if s_['full'] else (f"{who} {mv + ' and ' if moved else ''}merges with the {'cyclone' if low else 'anticyclone'} {s_['into']['box'][L][0]} around {when(tr[-1][0], L)}." if s_['into'] else f"{who} {mv + ', ' if moved else ''}is traced until {when(tr[-1][0], L)}, then breaks up.")
                s2 = (f"Central pressure {'rises' if dp > 0 else 'falls'} from {round(p0)} to {round(p1)} hPa." if dp else (f"Central pressure stays near {round(p0)} hPa." if steady else f"Central pressure is {round(p0)} hPa at the start and at the end."))
            paras.append(f"{em} {s1} {s2}")
            # one short line per system for a caption: where, which way, how it develops, the pressure
            kind_w = {'uz': 'siklon' if low else 'antisiklon', 'ru': 'циклон' if low else 'антициклон', 'en': 'cyclone' if low else 'anticyclone'}[L]
            wsh = {'uz': f"{where} {kind_w}", 'ru': f"{kind_w.capitalize()} {where}", 'en': f"{kind_w.capitalize()} {where}"}[L]
            way = (DIRS[L][dk] if L != 'en' else 'moves ' + DIRS[L][dk]) if moved else {'uz': 'joyida', 'ru': 'на месте', 'en': 'stationary'}[L]
            if s_['full']: tail = f"{trend or {'uz': 'o‘zgarmaydi', 'ru': 'без изменений', 'en': 'little change'}[L]} ({round(p0)}→{round(p1)} {'gPa' if L == 'uz' else 'гПа' if L == 'ru' else 'hPa'})"
            elif s_['into']: tail = {'uz': f"{when(tr[-1][0], L)} atrofida qo‘shilib ketadi", 'ru': f"около {when(tr[-1][0], L)} сливается с соседним", 'en': f"merges around {when(tr[-1][0], L)}"}[L]
            else: tail = {'uz': f"{when(tr[-1][0], L)} gacha, so‘ng yemiriladi", 'ru': f"до {when(tr[-1][0], L)}, затем разрушается", 'en': f"until {when(tr[-1][0], L)}, then breaks up"}[L]
            sl.append(f"{em} {wsh}: {way}, {tail}")
        out[L] = '\n\n'.join(paras); short[L] = '\n'.join(sl)
    out['short'] = short
    return out


def today_temps(data, start):
    """21.12.2026 (the owner: «прописать, какая температура будет в течение текущего дня»): the 14 regions' temperature today in the morning (08), the day (14)
    and the evening (20), Tashkent time — for the comment under the channel's radar post"""
    d0 = (data.run + dt.timedelta(hours=start + TZ)).date(); out = dict(date=d0.isoformat(), regions=[])
    for r in REGIONS:
        x = (r[3] - data.lon[0]) / RES; y = (data.lat[0] - r[4]) / RES; v = []
        for hl in (8, 14, 20):
            h = (dt.datetime.combine(d0, dt.time(hl)) - dt.timedelta(hours=TZ) - data.run.replace(tzinfo=None)).total_seconds() / 3600
            h = max(float(start), h); v.append(round(float(map_coordinates(data.temp(h), [[y], [x]], order=1, mode='nearest')[0])))
        out['regions'].append(dict(ru=r[0], uz=r[1], en=r[2], t=v))
    return out


def analyse(data, start, n):
    """{lang: {'p': text, 't': text}}: the regions' totals, snow, the wettest day; the daily ranges, frost, the trend."""
    hs = np.arange(0, n + 1); P = np.zeros((len(hs), len(REGIONS))); T = np.zeros_like(P)
    for i, h in enumerate(hs):
        a, b = data.prate(start + h), data.temp(start + h)
        for k, r in enumerate(REGIONS):
            x = (r[3] - data.lon[0]) / RES; y = (data.lat[0] - r[4]) / RES
            P[i, k] = float(map_coordinates(a, [[y], [x]], order=1, mode='nearest')[0]); T[i, k] = float(map_coordinates(b, [[y], [x]], order=1, mode='nearest')[0])
    loc = [data.run + dt.timedelta(hours=float(start + h) + TZ) for h in hs]; days = []
    for d in sorted({l.date() for l in loc}):
        ix = [i for i, l in enumerate(loc) if l.date() == d]
        if len(ix) >= 8: days.append((d, ix))
    out = {}
    for L in ('ru', 'uz', 'en'):
        A, li = AN[L], ['ru', 'uz', 'en'].index(L); nm = [r[li] for r in REGIONS]; tot = P[:-1].sum(axis=0) if len(hs) > 1 else P.sum(axis=0)
        # precipitation
        if tot.max() < 0.5: tp = A['none']
        else:
            top = [k for k in np.argsort(-tot)[:3] if tot[k] >= 0.5]
            lines = [f"{A['most']}: " + ', '.join(f"{nm[k]} {tot[k]:.0f} {A['mm']}" if tot[k] >= 1 else f"{nm[k]} {tot[k]:.1f} {A['mm']}" for k in top) + '.', A['wet'].format(n=int((tot >= 1).sum()))]
            sn = [nm[k] for k in np.argsort(-tot) if tot[k] >= 0.5 and (T[:, k][P[:, k] > 0.1].mean() if (P[:, k] > 0.1).any() else 9) < 0.5][:3]
            if sn: lines.append(A['snow'].format(l=', '.join(sn)))
            if len(days) > 1:
                dm = [(P[ix].sum(axis=0).mean(), d) for d, ix in days]; best = max(dm)
                if best[0] >= 0.3: lines.append(A['wetday'].format(d=WD[L][best[1].weekday()]))
            tp = '\n'.join(lines)
        # temperature
        lines = []
        for d, ix in days[:3]:
            mn = T[ix].min(axis=0); mx = T[ix].max(axis=0); f = lambda v: f'{v:+.0f}'.replace('+0', '0').replace('-0', '0') if abs(v) >= 0.5 else '0'
            lines.append(f"{WD[L][d.weekday()]}: {A['night']} " + A['rng'].format(a=f(mn.min()), b=f(mn.max())) + f", {A['day']} " + A['rng'].format(a=f(mx.min()), b=f(mx.max())))
        mn72 = T.min(axis=0); fr = int((mn72 < 0).sum())
        if fr: k = int(np.argmin(mn72)); lines.append(A['frost'].format(n=fr, r=nm[k], v=f'{mn72[k]:+.0f}'.replace('+', '')))
        else: lines.append(A['nofrost'])
        if len(days) >= 2:
            dlt = float(T[days[-1][1]].mean() - T[days[0][1]].mean())
            lines.append(A['up'].format(d=f'{abs(dlt):.0f}') if dlt >= 2 else A['down'].format(d=f'{abs(dlt):.0f}') if dlt <= -2 else A['flat'])
        out[L] = {'p': tp, 't': '\n'.join(lines)}
    return out


# ---- the figure ----
class Radar:
    def __init__(self, data, which, lang, start_h, hours=72, tstamp='', run_txt='', upd_txt='', layout='port'):
        self.lay = Y = (dict(LAY[layout], map=[0, 0.1, 1, 0.815], legbox=None) if AREA == 'world' and layout == 'land' else LAY[layout])
        if hours > 40 and not (AREA == 'world' and hours <= 72) and layout in ('land', 'vert', 'board') and EXT[0] < TAS[0] < EXT[1] and EXT[2] < TAS[1] < EXT[3]:   # 7 and 15 days: Tashkent's chart under the map (20.12.2026, the owner)
            pw = which == 'pressure'
            if layout == 'board': self.lay = Y = dict(Y, strip=None, map=[0, 0.205, 0.775, 0.733], tchart=[0.03, 0.062, 0.735, 0.11])   # the map above the chart (the owner: «динамика закрывает нижнюю часть карты»)
            elif layout == 'land': self.lay = Y = dict(Y, strip=None, map=[0, 0.205, 1, 0.727], tchart=[0.035, 0.06, 0.945, 0.1])
            else: self.lay = Y = dict(Y, strip=None, map=[0, 0.25, 1, 0.65], tchart=[0.075, 0.055, 0.89, 0.15])
        self.W, self.H = Y['size']; self.d, self.which, self.L, self.X = data, which, lang, TX[lang]; self.h0, self.n = start_h, hours; self.run_txt, self.upd_txt = run_txt, upd_txt
        self.fig = plt.figure(figsize=(self.W / DPI, self.H / DPI), dpi=DPI, facecolor='#eef2f6'); F = self.fig
        self.mapax = F.add_axes(Y['map']); ax = self.mapax; ax.set_xlim(EXT[0], EXT[1]); ax.set_ylim(fy(EXT[2]), fy(EXT[3])); ax.set_aspect(ASPECT, adjustable='box'); ax.axis('off'); ax.set_facecolor('#cfe2ef')
        land, UZ, sea = rings_in_ext()
        if PROJ: P_ = lambda a: np.column_stack([a[:, 0], fy(a[:, 1])]); land = [P_(a) for a in land]; UZ = [P_(a) for a in UZ]; sea = [P_(a) for a in sea]
        ax.add_patch(plt.Rectangle((EXT[0] - 5, float(fy(EXT[2])) - 5), EXT[1] - EXT[0] + 10, float(fy(EXT[3]) - fy(EXT[2])) + 10, fc='#cfe2ef', ec='none', zorder=0))
        for a in land: ax.add_patch(patch(a, fc='#f6f3ec' if AREA == 'ca' else '#f3f0e8', ec='none', zorder=1))
        for a in sea: ax.add_patch(patch(a, fc='#cfe2ef', ec='none', zorder=2))
        self.im = ax.imshow(np.zeros((2, 2, 4)), extent=(EXT[0], EXT[1], float(fy(EXT[2])), float(fy(EXT[3]))), origin='upper', zorder=3, interpolation='bilinear', aspect=ax.get_aspect())
        if PROJ:  # the rows of the picture are even in Miller's y: which data rows feed each (linear between two)
            ny = int(len(data.lat) * 1.35); yy = np.linspace(float(fy(EXT[3])), float(fy(EXT[2])), ny); fr_ = (data.lat[0] - fy_inv(yy)) / RES
            self.r0 = np.clip(np.floor(fr_).astype(int), 0, len(data.lat) - 1); self.r1 = np.clip(self.r0 + 1, 0, len(data.lat) - 1); self.rw = np.clip(fr_ - self.r0, 0, 1)[:, None, None]
        for a in land: ax.plot(a[:, 0], a[:, 1], color='#7f8d9d' if AREA == 'ca' else '#3d4a5a', lw=0.9 if AREA == 'ca' else 0.6, alpha=0.85, zorder=5)
        if not PROJ and EXT[0] < 72 and EXT[1] > 56 and EXT[2] < 44 and EXT[3] > 38:   # 21.12.2026 (the owner: «провести границы регионов на картах»): the 14 regions' borders, thin
            for a_ in json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']:
                for ring in a_['r']:
                    rr_ = np.asarray(ring, float)
                    if rr_.ndim == 2 and len(rr_) > 3: ax.plot(rr_[:, 0], rr_[:, 1], color='#3c4a63', lw=0.7, alpha=0.6, zorder=4.65, solid_joinstyle='round')
        if not PROJ:  # the coordinates, as in every Osmon map (tools/geoframe.py): a faint graticule; °E along the top edge, °N on both sides (21.12.2026)
            import geoframe as GF
            from matplotlib import patheffects as PE
            sx, sy = GF._step(EXT[1] - EXT[0]), GF._step(EXT[3] - EXT[2]); halo = [PE.withStroke(linewidth=3, foreground='#ffffffd0')]
            top_pad = 0.06 if layout == 'vert' else 0.012
            for v in GF._ticks(EXT[0], EXT[1], sx):
                ax.plot([v, v], [EXT[2], EXT[3]], color='#5b6b86', lw=0.5, alpha=0.22, zorder=4.6, ls=(0, (4, 4)))
                ax.text(v, 1 - top_pad, GF._lab(v, 'E', 'W'), transform=ax.get_xaxis_transform(), fontsize=10.5, fontweight='bold', color='#5b6b86', ha='center', va='top', zorder=4.7, path_effects=halo)
            for v in GF._ticks(EXT[2], EXT[3], sy):
                ax.plot([EXT[0], EXT[1]], [v, v], color='#5b6b86', lw=0.5, alpha=0.22, zorder=4.6, ls=(0, (4, 4)))
                for xx, ha in ((0.006, 'left'), (0.994, 'right')):
                    ax.text(xx, v, GF._lab(v, 'N', 'S'), transform=ax.get_yaxis_transform(), fontsize=10.5, fontweight='bold', color='#5b6b86', ha=ha, va='bottom', zorder=4.7, path_effects=halo)
        if AREA == 'world':  # the graticule over the colours, faint; latitudes written at the left edge
            for lo_ in range(-150, 181, 30): ax.plot([lo_, lo_], [fy(EXT[2]), fy(EXT[3])], color='white', lw=0.6, alpha=0.35, zorder=4.6)
            for la_ in (-30, 0, 30, 60):
                ax.plot([EXT[0], EXT[1]], [fy(la_), fy(la_)], color='white', lw=0.6 if la_ else 0.9, alpha=0.35 if la_ else 0.5, zorder=4.6)
                ax.text(EXT[0] + 1.2, fy(la_) + 1.0, f"{abs(la_)}°{'' if not la_ else ('N' if la_ > 0 else 'S')}", fontsize=10, color='#14233a', alpha=0.75, zorder=4.7, va='bottom')
        for a in UZ: ax.plot(a[:, 0], a[:, 1], color='#14233a' if AREA == 'ca' else '#d9531e', lw=2.2 if AREA == 'ca' else 1.6, alpha=0.95, zorder=6)
        ax.set_xlim(EXT[0], EXT[1]); ax.set_ylim(float(fy(EXT[2])), float(fy(EXT[3])))
        if which == 'wind':  # the flow: particles carried by the wind with fading tails (no arrows), and the boundaries of the speed classes
            from matplotlib.collections import LineCollection as LC
            self.rng = np.random.default_rng(7); self.NP, self.K = 5200, 8
            p0 = self._spawn(self.NP); self.trail = np.repeat(p0[:, None, :], self.K, axis=1); self.age = self.rng.integers(0, 60, self.NP)
            self.flow = LC([], linewidths=0.8, capstyle='round', zorder=5.6); ax.add_collection(self.flow); self.cs = None
            a_ = np.linspace(0.05, 0.75, self.K - 1); self.fc = np.zeros((self.NP * (self.K - 1), 4)); self.fc[:, :3] = rgba('#10203a')[:3]; self.fc[:, 3] = np.tile(a_ * 0.75, self.NP)
        self.lab = {}; self.rlab = []; self.tcirc = []
        for k, c in enumerate(CITIES):
            if AREA == 'ca' and (c[0] in UZ_IDS or c[0] in {'ast', 'krg', 'aqt'}): continue  # far northern cities: the top edge belongs to the regions' labels
            lo, la = c[4], float(fy(c[5]))
            if AREA == 'ca':  # the towns of the other countries: small and quiet, the regions of Uzbekistan come first
                ax.plot([lo], [la], 'o', ms=2.6, mfc='#5b6b7e', mec='none', alpha=0.8, zorder=7)
                t = ax.text(lo, la + LOFF * 0.6, '', ha='center', va='bottom', fontsize=9.5, fontweight='normal', color='#4d5c6e', zorder=7.5, bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.55))
            else:
                ax.plot([lo], [la], 'o', ms=4, mfc='#14233a', mec='white', mew=1.2, zorder=8)
                t = ax.text(lo, la + LOFF, '', ha='center', va='bottom', fontsize=10.5, fontweight='bold', color='#14233a', zorder=9, bbox=dict(boxstyle='round,pad=0.22', fc='white', ec='#14233a33', lw=0.8, alpha=0.93))
            self.lab[k] = t
        # the regions of Uzbekistan: labels at the edges of the map, a thin line to the point inside the region
        li = ['ru', 'uz', 'en'].index(lang)
        for r in REGIONS:
            ax.plot([r[3]], [r[4]], 'o', ms=5.5, mfc='#e07a4f', mec='white', mew=1.3, zorder=8)
            t = ax.annotate('', xy=(r[3], r[4]), xycoords='data', xytext=(r[5], r[6]), textcoords='data', ha='center', va='center', fontsize=13.5, fontweight='semibold', color='#26364d', zorder=9, annotation_clip=False,
                            bbox=dict(boxstyle='round,pad=0.36,rounding_size=0.8', fc='#ffffffe8', ec='#e07a4f99', lw=1.0), arrowprops=dict(arrowstyle='-', color='#e07a4fb0', lw=1.0, shrinkA=0, shrinkB=4))
            self.rlab.append((t, r[li], r))
            if not Y.get('board') and which in ('precip', 'wind'):
                self.tcirc.append((ax.text(r[3], r[4], '', fontsize=9.5, fontweight='bold', color='white', ha='center', va='center', zorder=9.5, bbox=dict(boxstyle='circle,pad=0.28', fc='#2f7de0', ec='white', lw=1.4)), r))
        # header
        BD = bool(Y.get('board'))
        F.add_artist(plt.Rectangle((0, 1 - Y['head']), 1, Y['head'], transform=F.transFigure, fc='#14233a', ec='none', zorder=1));   # 21.12.2026: the navy header of the Osmon films everywhere (the standard of the 15-day films) F.add_artist(plt.Rectangle((0, 1 - Y['head'] - 0.002), 1, 0.002, transform=F.transFigure, fc='#d9531e', ec='none', zorder=2))
        mark(F, Y['logo'][0], Y['logo'][1], Y['logo'][2], ink='#14233a', zorder=5); seal(F, 1 - 70 / self.W, Y['map'][1] + Y['map'][3] - 120 / self.H if self.W < self.H else 1 - Y['head'] - 80 / self.H, 120 if self.W < self.H else 116, zorder=22); F.text(Y['osmon'][0], Y['osmon'][1], 'osmon', fontsize=22, fontweight='bold', color='white', va='center')
        self.when = F.text(Y['when'][0], Y['when'][1], '', fontsize=19 if self.W > self.H else 20, fontweight='bold', color='#ffd29c', ha='right', va='center'); self.when2 = F.text(Y['when'][0], Y['when'][2], '', fontsize=13, color='#a9bdd6', ha='right', va='center')
        title = f"{self.X['p'] if which == 'precip' else self.X['w'] if which == 'wind' else {'ru': 'Циклоны и антициклоны', 'uz': 'Siklonlar va antisiklonlar', 'en': 'Cyclones and anticyclones'}[self.L] if which == 'pressure' else self.X['t']} · {self.X['h72']}"
        if Y.get('only'): title = {'ru': 'Метеограмма', 'uz': 'Meteogramma', 'en': 'Meteogram'}[self.L] + ' · ' + self.X['h72']; self.X = dict(self.X, area={'ru': 'Ташкент', 'uz': 'Toshkent', 'en': 'Tashkent'}[self.L])
        if layout in ('port', 'portm', 'mgv', 'vert'): F.text(Y['title'][0], Y['title'][1], f"{title} · {self.X['area']}", fontsize=Y['title'][2], fontweight='bold', color='white', ha='center', va='center', bbox=dict(boxstyle='round,pad=0.5', fc='#14233a', ec='none', alpha=0.85), zorder=20)
        elif BD: F.text(0.115, 0.969, f"{title} · { {'ru': 'Узбекистан', 'uz': 'O‘zbekiston', 'en': 'Uzbekistan'}[self.L]}", fontsize=19, fontweight='bold', color='white', ha='left', va='center', zorder=20)
        else: F.text(0.125, 0.966, f"{title} · {self.X['area']}", fontsize=19, fontweight='bold', color='white', ha='left', va='center', zorder=20)
        # legend
        self.tcls = t_classes()
        if which == 'pressure': self.tracks = pressure_tracks(data, self.h0, self.n)
        self.legend()   # 21.12.2026: the one standard legend on every map (the world, Europe, Asia too — legend_pro retired)
        if Y.get('board'): self.board_setup()
        # chart
        if Y.get('meteo'): self.meteo_setup(); self.footer()
        elif Y.get('chart'): self.chart_setup(); self.footer()
        if Y.get('tchart'): self.tchart_setup()
        elif Y.get('strip'): self.days_setup()
        if data.synthetic: F.text(Y['wm'][0], Y['wm'][1], self.X['test'], fontsize=54, fontweight='bold', color='#ff5a5f', alpha=0.28, ha='center', va='center', rotation=18, zorder=40)

    def _spawn(self, n):  # new particles, anywhere on the map
        return np.column_stack([self.rng.uniform(EXT[0], EXT[1], n), self.rng.uniform(EXT[2], EXT[3], n)])

    def _flow(self, u, v, S):
        d = self.d; ax = self.mapax; P = self.trail[:, -1]
        cy = (d.lat[0] - P[:, 1]) / RES; cx = (P[:, 0] - d.lon[0]) / RES
        uu = map_coordinates(u, [cy, cx], order=1, mode='nearest'); vv = map_coordinates(v, [cy, cx], order=1, mode='nearest')
        k = 0.011  # degrees per frame per m/s: 10 m/s ≈ 1.3° a second at 12 frames
        N = np.column_stack([P[:, 0] + uu * k / np.cos(np.radians(P[:, 1])), P[:, 1] + vv * k])
        self.trail = np.roll(self.trail, -1, axis=1); self.trail[:, -1] = N; self.age += 1
        dead = (self.age > 70 + (np.arange(self.NP) % 30)) | (N[:, 0] < EXT[0]) | (N[:, 0] > EXT[1]) | (N[:, 1] < EXT[2]) | (N[:, 1] > EXT[3]) | (np.hypot(uu, vv) < 0.4)
        if dead.any(): q = self._spawn(int(dead.sum())); self.trail[dead] = q[:, None, :]; self.age[dead] = 0
        seg = np.stack([self.trail[:, :-1], self.trail[:, 1:]], axis=2).reshape(-1, 2, 2); self.flow.set_segments(seg); self.flow.set_color(self.fc)
        if self.cs is not None: self.cs.remove()
        self.cs = ax.contour(d.lon, d.lat, S, levels=[4, 8, 12, 15, 18, 22], colors='white', linewidths=0.9, alpha=0.75, zorder=5.4)

    def hr_dt(self, h): return self.d.run + dt.timedelta(hours=float(h))

    def local(self, h): return self.hr_dt(h) + dt.timedelta(hours=TZ)

    def legend_panel(self):
        """The board's legend in the regions panel, under the list (21.12.2026, the owner: «легенду перевести направо»): the title and unit, the class
        cells in a row (rain and snow for the precipitation), the values at the edges, the plain words, the thunderstorm"""
        from matplotlib.patches import FancyBboxPatch as FB, Polygon as PG
        F, L, Y = self.fig, self.L, self.lay; PX = Y.get('px', 0.70); INK, MUT = '#14233a', '#5b6b7e'
        px = lambda v: v / self.W; py = lambda v: v / self.H
        x0, x1, top = PX + 0.014, 0.988, 0.345
        F.add_artist(plt.Rectangle((PX + 0.008, 0.372), 0.988 - PX - 0.008, 0.0012, transform=F.transFigure, fc='#dfe5ec', ec='none', zorder=11))
        title = {'precip': {'ru': 'Осадки', 'uz': 'Yog‘in', 'en': 'Precipitation'}, 'temp': {'ru': 'Температура', 'uz': 'Harorat', 'en': 'Temperature'}, 'wind': {'ru': 'Ветер', 'uz': 'Shamol', 'en': 'Wind'}}[self.which][L]
        unit = {'precip': {'ru': 'мм за 3 часа', 'uz': 'mm, 3 soatda', 'en': 'mm per 3 h'}, 'temp': {'ru': '°C', 'uz': '°C', 'en': '°C'}, 'wind': {'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'}}[self.which][L]
        F.text(x0, top, title, fontsize=13.5, fontweight='bold', color=INK, va='center', zorder=12)
        F.text(x1, top, unit, fontsize=10.5, fontweight='bold', color='#e0642a', ha='right', va='center', zorder=12, bbox=dict(boxstyle='round,pad=0.3,rounding_size=0.7', fc='#fff1e8', ec='none'))
        land = np.array(matplotlib.colors.to_rgb('#f3f0e8'))
        over = lambda c: tuple(np.array(c[:3]) * c[3] + land * (1 - c[3])) if len(c) == 4 else matplotlib.colors.to_rgb(c)
        def row(xa, y, h, cols, edges=None, fm=str, every=1):
            n = len(cols); g = px(2); cw = (x1 - xa - g * (n - 1)) / n
            for i, c in enumerate(cols): F.add_artist(FB((xa + i * (cw + g), y), cw, h, boxstyle=f'round,pad=0,rounding_size={px(3)}', transform=F.transFigure, fc=c, ec='none', zorder=11))
            if edges is not None:
                for i, v in enumerate(edges):
                    if i % every == 0: F.text(xa + i * (cw + g) - (g / 2 if i else 0), y - py(5), fm(v), fontsize=9, color=INK, ha='center', va='top', zorder=12, fontweight='bold' if v == 0 and self.which == 'temp' else 'normal')
            return lambda i: xa + i * (cw + g)
        def words(edge, y, G):
            for a_, b_, nm in G:
                xa, xb = edge(a_) + px(3), edge(b_) - px(5); F.add_artist(plt.Line2D([xa, xa, xb, xb], [y + py(5), y, y, y + py(5)], transform=F.transFigure, color='#b9c3cf', lw=1.1, zorder=11))
                F.text((xa + xb) / 2, y - py(3), nm, fontsize=9, color=MUT, ha='center', va='top', zorder=12)
        fmm = lambda v: f'{v:g}'.replace('.', ',')
        if self.which == 'precip':
            n = len(P_LEV) - 1; xa = x0 + px(64); h = py(20); y1_, y2_ = top - py(36), top - py(36) - py(26)
            row(xa, y1_, h, [over(RAIN_L[min(i, len(RAIN_L) - 1)]) for i in range(n)])
            e = row(xa, y2_, h, [over(SNOW_L[min(i, len(SNOW_L) - 1)]) for i in range(n)], P_LEV, fmm)
            for yy, nm, col in ((y1_, {'ru': 'дождь', 'uz': 'yomg‘ir', 'en': 'rain'}[L], '#2f7de0'), (y2_, {'ru': 'снег', 'uz': 'qor', 'en': 'snow'}[L], '#7b4fd6')):
                F.text(x0, yy + h / 2, nm, fontsize=10.5, fontweight='bold', color=col, va='center', zorder=12)
            G = {'ru': ['слабый', 'умер.', 'сильн.', 'оч. сильн.'], 'uz': ['kuchsiz', 'o‘rtacha', 'kuchli', 'juda kuchli'], 'en': ['light', 'moder.', 'heavy', 'very heavy']}[L]
            words(e, y2_ - py(26), [(0, 3, G[0]), (3, 6, G[1]), (6, 8, G[2]), (8, 10, G[3])])
            by = y2_ - py(66); la_ = F.add_axes([x0, by - py(10), px(20), py(20)]); la_.set_xlim(-1, 1); la_.set_ylim(-1.1, 1.1); la_.axis('off'); la_.set_zorder(13)
            la_.scatter([0], [0], marker=BOLT, s=190, c='#ffc21a', edgecolors='#5c3d00', linewidths=1.0)
            F.text(x0 + px(24), by, {'ru': 'гроза (ECMWF: энергия неустойчивости)', 'uz': 'momaqaldiroq (ECMWF)', 'en': 'thunderstorm (ECMWF CAPE)'}[L], fontsize=9.5, color=MUT, va='center', zorder=12)
        elif self.which == 'temp':
            cols = [over(tuple(list(c[:3]) + [0.92])) for c in self.tcls[1:-1]]; h = py(22); y_ = top - py(40)
            e = row(x0, y_, h, cols, TE[:len(cols) + 1], lambda v: (f'+{v}' if v > 0 else str(v).replace('-', '−')), every=2)
            G = {'ru': ['мороз', 'холодно', 'прохладно', 'тепло', 'жарко'], 'uz': ['qattiq sovuq', 'sovuq', 'salqin', 'iliq', 'issiq'], 'en': ['frost', 'cold', 'cool', 'warm', 'hot']}[L]
            ix = lambda v: TE.index(v); words(e, y_ - py(30), [(0, ix(-16), G[0]), (ix(-16), ix(0), G[1]), (ix(0), ix(12), G[2]), (ix(12), ix(24), G[3]), (ix(24), len(cols), G[4])])
        else:
            n = len(W_LEV) - 1; h = py(22); y_ = top - py(40)
            e = row(x0, y_, h, [W_C[i] for i in range(n)], W_LEV, str)
            G = {'ru': ['слабый', 'умер.', 'сильный', 'оч. сильн.', 'шторм'], 'uz': ['kuchsiz', 'mo‘tadil', 'kuchli', 'j. kuchli', 'bo‘ron'], 'en': ['light', 'moder.', 'strong', 'v. strong', 'storm']}[L]
            iw = lambda v: W_LEV.index(v); words(e, y_ - py(30), [(0, iw(6), G[0]), (iw(6), iw(10), G[1]), (iw(10), iw(15), G[2]), (iw(15), iw(22), G[3]), (iw(22), n, G[4])])

    def legend_vert(self):
        """The legend standing up at the left edge of the map, in every film (21.12.2026, the owner: «легенду ставь вертикально во всех видео, чтобы
        нижнюю динамику сделать виднее»): a white card; the title and the unit; the class cells from low (bottom) to high (top), the values at their edges"""
        from matplotlib.patches import FancyBboxPatch as FB, Polygon as PG
        F, L, Y = self.fig, self.L, self.lay; x, y, w, h = Y['vleg']; vt = self.W < self.H
        px = lambda v: v / self.W; py = lambda v: v / self.H; INK, MUT = '#14233a', '#5b6b7e'; fs = 1.25 if vt else 1.0
        F.add_artist(FB((x + px(3), y - py(4)), w, h, boxstyle=f'round,pad=0,rounding_size={px(12)}', transform=F.transFigure, fc=INK, ec='none', alpha=0.08, zorder=9))
        F.add_artist(FB((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={px(12)}', transform=F.transFigure, fc='white', ec='#14233a1a', lw=1, zorder=10))
        title = {'precip': {'ru': 'Осадки', 'uz': 'Yog‘in', 'en': 'Precip.'}, 'temp': {'ru': 'Темп.', 'uz': 'Harorat', 'en': 'Temp.'}, 'wind': {'ru': 'Ветер', 'uz': 'Shamol', 'en': 'Wind'},
                 'pressure': {'ru': 'Давление', 'uz': 'Bosim', 'en': 'Pressure'}}[self.which][L]
        unit = {'precip': {'ru': 'мм / 3 ч', 'uz': 'mm / 3 s', 'en': 'mm / 3 h'}, 'temp': {'ru': '°C', 'uz': '°C', 'en': '°C'}, 'wind': {'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'}, 'pressure': {'ru': 'гПа', 'uz': 'gPa', 'en': 'hPa'}}[self.which][L]
        cx = x + w / 2; ty = y + h - py(20 * fs)
        F.text(cx, ty, title, fontsize=13.5 * fs, fontweight='bold', color=INK, ha='center', va='center', zorder=12)
        F.text(cx, ty - py(22 * fs), unit, fontsize=10.5 * fs, fontweight='bold', color='#e0642a', ha='center', va='center', zorder=12)
        land = np.array(matplotlib.colors.to_rgb('#f3f0e8'))
        over = lambda c: tuple(np.array(c[:3]) * c[3] + land * (1 - c[3])) if len(c) == 4 else matplotlib.colors.to_rgb(c)
        top = ty - py(44 * fs); bot = y + py((58 if self.which == 'precip' else 66 if self.which == 'pressure' else 16) * fs)
        def column(xa, cw, cols, edges=None, labx=None, fm=str, every=1, ha='left'):
            n = len(cols); g = py(2); ch = (top - bot - g * (n - 1)) / n
            for i, c in enumerate(cols):
                F.add_artist(FB((xa, bot + i * (ch + g)), cw, ch, boxstyle=f'round,pad=0,rounding_size={px(3)}', transform=F.transFigure, fc=c, ec='none', zorder=11))
            if edges is not None:
                for i, v in enumerate(edges):
                    if i % every: continue
                    F.text(labx, bot + i * (ch + g) - g / 2, fm(v), fontsize=9.5 * fs, color=INK, ha=ha, va='center', zorder=12, fontweight='bold' if v == 0 and self.which == 'temp' else 'normal')
        fmm = lambda v: f'{v:g}'.replace('.', ',')
        if self.which == 'precip':
            n = len(P_LEV) - 1; cw = px(22 * fs); xa = x + px(12 * fs)
            column(xa, cw, [over(RAIN_L[min(i, len(RAIN_L) - 1)]) for i in range(n)])
            column(xa + cw + px(5 * fs), cw, [over(SNOW_L[min(i, len(SNOW_L) - 1)]) for i in range(n)], P_LEV, xa + 2 * cw + px(10 * fs), fmm)
            yy = bot - py(18 * fs); dx_ = xa + cw / 2
            pts = [(dx_ + px(6 * fs) * np.cos(a_), yy - py(2) + py(6 * fs) * np.sin(a_)) for a_ in np.linspace(0.78 * np.pi, 2.22 * np.pi, 24)] + [(dx_, yy + py(10 * fs))]
            F.add_artist(PG(pts, closed=True, transform=F.transFigure, fc='#2f7de0', ec='none', zorder=12))
            sx_ = xa + cw * 1.5 + px(5 * fs)
            for a_ in (0, np.pi / 3, 2 * np.pi / 3): F.add_artist(plt.Line2D([sx_ - px(8 * fs) * np.cos(a_), sx_ + px(8 * fs) * np.cos(a_)], [yy - py(8 * fs) * np.sin(a_), yy + py(8 * fs) * np.sin(a_)], transform=F.transFigure, color='#7b4fd6', lw=2, solid_capstyle='round', zorder=12))
            by = y + py(16 * fs); la_ = F.add_axes([x + px(8 * fs), by - py(10 * fs), px(20 * fs), py(20 * fs)]); la_.set_xlim(-1, 1); la_.set_ylim(-1.1, 1.1); la_.axis('off'); la_.set_zorder(13)
            la_.scatter([0], [0], marker=BOLT, s=200 * fs, c='#ffc21a', edgecolors='#5c3d00', linewidths=1.0)
            F.text(x + px(32 * fs), by, {'ru': 'гроза', 'uz': 'momaqaldiroq', 'en': 'storm'}[L], fontsize=10 * fs, color=MUT, va='center', zorder=12)
        elif self.which == 'temp':
            cols = [over(tuple(list(c[:3]) + [0.92])) for c in self.tcls[1:-1]]; cw = px(26 * fs); xa = x + px(14 * fs)
            column(xa, cw, cols, TE[:len(cols) + 1], xa + cw + px(8 * fs), lambda v: (f'+{v}' if v > 0 else str(v).replace('-', '−')), every=2)
        elif self.which == 'wind':
            cw = px(26 * fs); xa = x + px(14 * fs); column(xa, cw, [W_C[i] for i in range(len(W_LEV) - 1)], W_LEV, xa + cw + px(8 * fs), str)
        else:
            lv = list(range(980, 1051, 10)); cw = px(26 * fs); xa = x + px(14 * fs)
            column(xa, cw, [P_CMAP(((lv[i] + lv[i + 1]) / 2 - 980) / 70)[:3] for i in range(len(lv) - 1)], lv, xa + cw + px(8 * fs), str)
            HL = {'ru': ('Н', 'В', 'циклон', 'антицикл.'), 'uz': ('P', 'Y', 'siklon', 'antisiklon'), 'en': ('L', 'H', 'cyclone', 'anticyclone')}[L]
            for k, (ch, col, txt) in enumerate(((HL[0], '#d23a3a', HL[2]), (HL[1], '#2f62d9', HL[3]))):
                yy = y + py((44 - 24 * k) * fs); F.text(x + px(20 * fs), yy, ch, fontsize=9.5 * fs, fontweight='bold', color='white', ha='center', va='center', zorder=12, bbox=dict(boxstyle='circle,pad=0.22', fc=col, ec='white', lw=1.2))
                F.text(x + px(34 * fs), yy, txt, fontsize=9.5 * fs, color=INK, va='center', zorder=12)

    def legend_world(self):
        """The legend of the precipitation, temperature and wind maps, one design for the landscape and the vertical films (21.12.2026, the owner: «легенду
        сделай на мировом уровне»): a white card; a bold title with the unit chip; rounded class cells in the map's own colours with the values written
        inside; icons for rain and snow; the plain words for the intensity under brackets."""
        from matplotlib.patches import FancyBboxPatch as FB, Polygon as PG
        F, X, L = self.fig, self.X, self.L; vt = self.W < self.H
        hh_ = {'precip': (0.088, 0.152), 'temp': (0.078, 0.128), 'wind': (0.07, 0.112), 'pressure': (0.088, 0.152)}[self.which]; bx = (0.03, 0.012, 0.94, hh_[0]) if vt else (0.014, 0.018, self.lay.get('legw', 0.40), hh_[1])
        px = lambda v: v / self.W; py = lambda v: v / self.H      # pixels → figure fractions
        INK, MUT = '#14233a', '#5b6b7e'
        F.add_artist(FB((bx[0] + px(3), bx[1] - py(4)), bx[2], bx[3], boxstyle=f'round,pad=0,rounding_size={px(14)}', transform=F.transFigure, fc='#14233a', ec='none', alpha=0.08, zorder=9))
        F.add_artist(FB(bx[:2], bx[2], bx[3], boxstyle=f'round,pad=0,rounding_size={px(14)}', transform=F.transFigure, fc='white', ec='#14233a1a', lw=1, zorder=10))
        x0 = bx[0] + px(20); x1 = bx[0] + bx[2] - px(20); top = bx[1] + bx[3] - py(24)
        unit = {'precip': {'ru': 'мм за 3 часа', 'uz': 'mm, 3 soatda', 'en': 'mm per 3 h'}, 'temp': {'ru': '°C', 'uz': '°C', 'en': '°C'}, 'wind': {'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'}, 'pressure': {'ru': 'гПа', 'uz': 'gPa', 'en': 'hPa'}}[self.which][L]
        title = {'precip': {'ru': 'Осадки', 'uz': 'Yog‘in', 'en': 'Precipitation'}, 'temp': {'ru': 'Температура воздуха', 'uz': 'Havo harorati', 'en': 'Air temperature'},
                 'wind': {'ru': 'Ветер на высоте 10 м', 'uz': 'Shamol, 10 m balandlikda', 'en': 'Wind at 10 m'},
                 'pressure': {'ru': 'Давление на уровне моря', 'uz': 'Dengiz sathidagi bosim', 'en': 'Sea-level pressure'}}[self.which][L]
        fs = 1.2 if vt else 1.0
        F.text(x0, top, title, fontsize=14.5 * fs, fontweight='bold', color=INK, va='center', zorder=12)
        F.text(x1, top, unit, fontsize=11 * fs, fontweight='bold', color='#e0642a', ha='right', va='center', zorder=12,
               bbox=dict(boxstyle='round,pad=0.35,rounding_size=0.8', fc='#fff1e8', ec='none'))
        def cells(xa, xb, y, h, cols, labels, f=8.5):
            n = len(cols); g = px(3); cw = (xb - xa - g * (n - 1)) / n
            for i, (c, t) in enumerate(zip(cols, labels)):
                rgb = np.array(matplotlib.colors.to_rgb(c)); F.add_artist(FB((xa + i * (cw + g), y), cw, h, boxstyle=f'round,pad=0,rounding_size={px(5)}', transform=F.transFigure, fc=rgb, ec='none', zorder=11))
                if t: F.text(xa + i * (cw + g) + cw / 2, y + h / 2, t, fontsize=f * fs, fontweight='bold', color='white' if (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) < 0.58 else INK, ha='center', va='center', zorder=12)
            return lambda i: xa + i * (cw + g) - (g / 2 if 0 < i < n else 0)     # the x of the edge before cell i
        def groups(edge, y, G, f=10):
            for a_, b_, nm in G:
                xa, xb = edge(a_) + px(4), edge(b_) - px(4); F.add_artist(plt.Line2D([xa, xa, xb, xb], [y + py(6), y, y, y + py(6)], transform=F.transFigure, color='#b9c3cf', lw=1.2, zorder=11))
                F.text((xa + xb) / 2, y - py(4), nm, fontsize=f * fs, color=MUT, ha='center', va='top', zorder=12)
        fm = lambda v: f'{v:g}'.replace('.', ',')
        land = np.array(matplotlib.colors.to_rgb('#f3f0e8'))
        over = lambda c: tuple(np.array(c[:3]) * c[3] + land * (1 - c[3])) if len(c) == 4 else c
        if self.which == 'precip':
            lab_w = px(118 if vt else 92); xa = x0 + lab_w; h = py(26 if vt else 22); n = len(P_LEV) - 1
            rows = ((RAIN_L, {'ru': 'дождь', 'uz': 'yomg‘ir', 'en': 'rain'}[L], 'drop'), (SNOW_L, {'ru': 'снег', 'uz': 'qor', 'en': 'snow'}[L], 'flake'))
            ys = (top - py(48 if vt else 44), top - py(48 if vt else 44) - h - py(8))
            for (cols, nm, ic), y in zip(rows, ys):
                edge = cells(xa, x1, y, h, [over(cols[min(i, len(cols) - 1)]) for i in range(n)], [f'{fm(P_LEV[i])}–{fm(P_LEV[i + 1])}' for i in range(n)], f=8.2 if not vt else 8.8)
                cx, cy, r = x0 + px(10), y + h / 2, py(9)
                if ic == 'drop':
                    t_ = np.linspace(0, 2 * np.pi, 40); xs = cx + px(9) * 0.75 * np.sin(t_) * np.where(np.cos(t_) < 0, 1, 1 - 0.0 * np.cos(t_)); pts = []
                    for a_ in np.linspace(-np.pi / 2, 3 * np.pi / 2, 40): pts.append((cx + px(8) * np.cos(a_), cy - py(2) + py(8) * np.sin(a_)))
                    pts = [(cx + px(7.5) * np.cos(a_), cy - py(3) + py(7.5) * np.sin(a_)) for a_ in np.linspace(0.5 * np.pi + 0.28 * np.pi, 2.5 * np.pi - 0.28 * np.pi, 30)] + [(cx, cy + py(12))]
                    F.add_artist(PG(pts, closed=True, transform=F.transFigure, fc='#2f7de0', ec='none', zorder=12))
                else:
                    for a_ in (0, np.pi / 3, 2 * np.pi / 3):
                        F.add_artist(plt.Line2D([cx - px(10) * np.cos(a_), cx + px(10) * np.cos(a_)], [cy - py(10) * np.sin(a_), cy + py(10) * np.sin(a_)], transform=F.transFigure, color='#7b4fd6', lw=2.2, solid_capstyle='round', zorder=12))
                F.text(x0 + px(26), y + h / 2, nm, fontsize=11.5 * fs, fontweight='bold', color=INK, va='center', zorder=12)
            G = {'ru': ['слабый', 'умеренный', 'сильный', 'очень сильный'], 'uz': ['kuchsiz', 'o‘rtacha', 'kuchli', 'juda kuchli'], 'en': ['light', 'moderate', 'heavy', 'very heavy']}[L]
            tw_ = {'ru': 'гроза', 'uz': 'momaqaldiroq', 'en': 'thunderstorm'}[L]; tx_ = x0 + px(150 if vt else 120)
            la_ = F.add_axes([tx_ - px(30), top - py(12), px(24), py(24)]); la_.set_xlim(-1, 1); la_.set_ylim(-1.1, 1.1); la_.axis('off'); la_.set_zorder(13)
            la_.scatter([0], [0], marker=BOLT, s=260 * fs, c='#ffc21a', edgecolors='#5c3d00', linewidths=1.1)
            F.text(tx_ - px(2), top, tw_, fontsize=10.5 * fs, color=MUT, va='center', zorder=12)
            groups(edge, ys[1] - py(9), [(0, 3, G[0]), (3, 6, G[1]), (6, 8, G[2]), (8, 10, G[3])])
        elif self.which == 'temp':
            cols = [matplotlib.colors.to_hex(c[:3]) for c in self.tcls[1:-1]] if hasattr(self, 'tcls') else [matplotlib.colors.to_hex(c[:3]) for c in t_classes()[1:-1]]
            h = py(26 if vt else 24); y = top - py(50 if vt else 46)
            edge = cells(x0, x1, y, h, [over(np.array(list(matplotlib.colors.to_rgb(c)) + [0.92])) for c in cols], [''] * len(cols))
            for i, v in enumerate(TE[1:], start=1):
                if v % 8 == 0: F.text(edge(i), y - py(5), (f'+{v}' if v > 0 else str(v).replace('-', '−')), fontsize=10 * fs, color=INK, ha='center', va='top', zorder=12, fontweight='bold' if v == 0 else 'normal')
            G = {'ru': ['сильный мороз', 'мороз', 'прохладно', 'тепло', 'жарко'], 'uz': ['qattiq sovuq', 'sovuq', 'salqin', 'iliq', 'issiq'], 'en': ['severe frost', 'frost', 'cool', 'warm', 'hot']}[L]
            ix = lambda v: TE.index(v)
            groups(edge, y - py(30), [(0, ix(-16), G[0]), (ix(-16), ix(0), G[1]), (ix(0), ix(12), G[2]), (ix(12), ix(24), G[3]), (ix(24), len(cols), G[4])])
        elif self.which == 'pressure':
            lv = list(range(980, 1051, 10)); n = len(lv) - 1; h = py(26 if vt else 24); y = top - py(50 if vt else 46)
            cols = [P_CMAP(((lv[i] + lv[i + 1]) / 2 - 980) / 70) for i in range(n)]
            edge = cells(x0, x1, y, h, [c[:3] for c in cols], [f'{lv[i]}–{lv[i + 1]}' for i in range(n)], f=8.6 if not vt else 9.2)
            G = {'ru': ['циклон', 'норма', 'антициклон'], 'uz': ['siklon', 'me’yor', 'antisiklon'], 'en': ['cyclone', 'normal', 'anticyclone']}[L]
            groups(edge, y - py(9), [(0, 3, G[0]), (3, 4, G[1]), (4, n, G[2])])
            HL = {'ru': ('Н', 'В', 'центр циклона', 'центр антициклона', 'путь центра'), 'uz': ('P', 'Y', 'siklon markazi', 'antisiklon markazi', 'markaz yo‘li'), 'en': ('L', 'H', 'cyclone centre', 'anticyclone centre', 'path of the centre')}[L]
            ky = y - py(52 if vt else 50); xs = [x0, x0 + (x1 - x0) * 0.33, x0 + (x1 - x0) * 0.72]
            for xk, (ch, col, txt) in zip(xs[:2], ((HL[0], '#d23a3a', HL[2]), (HL[1], '#2f62d9', HL[3]))):
                F.text(xk + px(11), ky, ch, fontsize=11 * fs, fontweight='bold', color='white', ha='center', va='center', zorder=12, bbox=dict(boxstyle='circle,pad=0.25', fc=col, ec='white', lw=1.4))
                F.text(xk + px(28), ky, txt, fontsize=10.5 * fs, color=INK, va='center', zorder=12)
            F.add_artist(plt.Line2D([xs[2], xs[2] + px(30)], [ky, ky], transform=F.transFigure, color='#2f62d9', lw=2.6, solid_capstyle='round', zorder=12)); F.text(xs[2] + px(38), ky, HL[4], fontsize=10.5 * fs, color=INK, va='center', zorder=12)
        else:
            n = len(W_LEV) - 1; h = py(26 if vt else 24); y = top - py(50 if vt else 46)
            cols = [W_C[i] for i in range(n)]
            edge = cells(x0, x1, y, h, cols, [f'{W_LEV[i]}–{W_LEV[i + 1]}' for i in range(n)], f=8.6 if not vt else 9.2)
            G = {'ru': ['слабый', 'умеренный', 'сильный', 'очень сильный', 'шторм'], 'uz': ['kuchsiz', 'mo‘tadil', 'kuchli', 'juda kuchli', 'bo‘ron'], 'en': ['light', 'moderate', 'strong', 'very strong', 'storm']}[L]
            iw = lambda v: W_LEV.index(v)
            groups(edge, y - py(9), [(0, iw(6), G[0]), (iw(6), iw(10), G[1]), (iw(10), iw(15), G[2]), (iw(15), iw(22), G[3]), (iw(22), n, G[4])])

    def board_setup(self):
        """The «board» (21.12.2026, the owner: «возьми этот пример» — the fog film): a navy header; the map of Uzbekistan on the left with a circle in every
        region (its colour: the class on the map, inside: the temperature or the wind); a note and the date card on the map; on the right the regions
        as rows with a bar and the value, Tashkent city marked"""
        from matplotlib.patches import FancyBboxPatch as FB
        F, X, L, Y, ax = self.fig, self.X, self.L, self.lay, self.mapax; li = ['ru', 'uz', 'en'].index(L); INK, MUT = '#14233a', '#5b6b7e'
        for t, _, _ in self.rlab: t.set_visible(False)
        for t in self.lab.values(): t.set_visible(False)
        PX = Y.get('px', 0.70); F.add_artist(plt.Rectangle((PX, 0), 1 - PX, 1 - Y['head'], transform=F.transFigure, fc='white', ec='none', zorder=10))
        F.add_artist(plt.Rectangle((PX, 0), 0.0012, 1 - Y['head'], transform=F.transFigure, fc='#dfe5ec', ec='none', zorder=11))
        # the note (the date stands in the header, as in every Osmon film)
        note = {'precip': {'ru': 'Осадки — сумма за 3 часа, мм.\nВ кружке — температура воздуха.', 'uz': 'Yog‘in — 3 soatlik miqdor, mm.\nDoirada — havo harorati.', 'en': 'Precipitation: 3-hour total, mm.\nIn the circle: air temperature.'},
                'temp': {'ru': 'Температура воздуха на 2 м.\nВ кружке — значение в регионе.', 'uz': 'Havo harorati, 2 m.\nDoirada — viloyatdagi qiymat.', 'en': 'Air temperature at 2 m.\nIn the circle: the region’s value.'},
                'wind': {'ru': 'Ветер на высоте 10 м, м/с.\nВ кружке — скорость в регионе.', 'uz': 'Shamol 10 m balandlikda, m/s.\nDoirada — viloyatdagi tezlik.', 'en': 'Wind at 10 m, m/s.\nIn the circle: the region’s speed.'}}.get(self.which, {}).get(L)
        if note: F.text(0.11, 0.866, note, fontsize=12.5, color=INK, ha='left', va='center', zorder=21, linespacing=1.5, bbox=dict(boxstyle='round,pad=0.7,rounding_size=0.6', fc='white', ec='#14233a1a', lw=1))
        # the circles
        self.bd_c = []
        for r in REGIONS:
            c = ax.text(r[3], r[4], '', fontsize=10.5, fontweight='bold', color='white', ha='center', va='center', zorder=10, bbox=dict(boxstyle='circle,pad=0.32', fc='#9aa5b1', ec='white', lw=1.6))
            ox, oy, ha_, va_ = {'Фергана': (0, -0.42, 'center', 'top'), 'Андижан': (0.36, 0, 'left', 'center')}.get(r[0], (0, 0.42, 'center', 'bottom'))   # 21.12.2026 (the owner): Fergana's name below, Andijan's to the right
            n_ = ax.text(r[3] + ox, r[4] + oy, r[li], fontsize=10.5, fontweight='semibold', color=INK, ha=ha_, va=va_, zorder=10, bbox=dict(boxstyle='round,pad=0.18', fc='#ffffffcc', ec='none'))
            self.bd_c.append(c)
        # the panel
        ttl = {'precip': {'ru': 'Регионы · осадки', 'uz': 'Viloyatlar · yog‘in', 'en': 'Regions · precipitation'}, 'temp': {'ru': 'Регионы · температура', 'uz': 'Viloyatlar · harorat', 'en': 'Regions · temperature'},
               'wind': {'ru': 'Регионы · ветер', 'uz': 'Viloyatlar · shamol', 'en': 'Regions · wind'}}.get(self.which, {}).get(L, '')
        sub = {'precip': {'ru': 'мм за 3 часа · температура', 'uz': 'mm, 3 soatda · harorat', 'en': 'mm per 3 h · temperature'}, 'temp': {'ru': '°C, на 2 м · каждые 3 часа', 'uz': '°C, 2 m · har 3 soatda', 'en': '°C at 2 m · every 3 h'},
               'wind': {'ru': 'м/с, на 10 м · каждые 3 часа', 'uz': 'm/s, 10 m · har 3 soatda', 'en': 'm/s at 10 m · every 3 h'}}.get(self.which, {}).get(L, '')
        F.text(PX + 0.014, 0.895, ttl, fontsize=15, fontweight='bold', color=INK, va='center', zorder=12); F.text(PX + 0.014, 0.866, sub, fontsize=10.5, color=MUT, va='center', zorder=12)
        order = [k for k, r in enumerate(REGIONS) if 'Ташкент' not in r[0]] + [k for k, r in enumerate(REGIONS) if 'Ташкент' in r[0]]
        n = len(order); y0, y1 = 0.80, 0.385; dy = (y0 - y1) / n; self.bd_rows = []
        for j, k in enumerate(order):
            r = REGIONS[k]; y = y0 - (j + 0.5) * dy; city = r[0] == 'г. Ташкент'
            if city: F.add_artist(FB((PX + 0.006, y - dy * 0.45), 0.988 - PX - 0.006, dy * 0.9, boxstyle='round,pad=0,rounding_size=0.005', transform=F.transFigure, fc='#fff1e8', ec='none', zorder=11))
            F.text(PX + 0.012, y, r[li], fontsize=11.5, fontweight='bold' if city else 'semibold', color=INK, va='center', zorder=12)
            F.add_artist(plt.Rectangle((PX + 0.094, y - 0.006), 0.045, 0.012, transform=F.transFigure, fc='#eef2f6', ec='none', zorder=12))
            bar = plt.Rectangle((PX + 0.094, y - 0.006), 0.001, 0.012, transform=F.transFigure, fc='#9aa5b1', ec='none', zorder=13); F.add_artist(bar)
            v = F.text(0.99, y, '', fontsize=11.5, fontweight='bold', color=INK, ha='right', va='center', zorder=13)
            self.bd_rows.append((k, bar, v))
        F.text(PX + 0.014, 0.046, 'ECMWF IFS · open data', fontsize=10, color=MUT, va='center', zorder=12)
        F.text(PX + 0.014, 0.022, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=9.5, fontweight='bold', color=INK, va='center', zorder=12)
        self.bd = True

    def board_update(self, hh):
        d = self.d; ms = {'ru': 'мм', 'uz': 'mm', 'en': 'mm'}[self.L]; ws = {'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'}[self.L]
        land = np.array(matplotlib.colors.to_rgb('#f3f0e8'))
        def pcol(v, t):
            if v < 0.1: return '#9aa5b1'
            Lc = SNOW_L if t <= 0.5 else RAIN_L; c = Lc[int(np.clip(np.searchsorted(P_LEV, v, side='right') - 1, 0, len(Lc) - 1))]
            return tuple(np.array(c[:3]) * max(c[3], 0.85) + land * (1 - max(c[3], 0.85)))
        tf = lambda t: f"{t:+.0f}°".replace('+0°', '0°').replace('-0°', '0°').replace('-', '−')
        for k, r in enumerate(REGIONS):
            c = ('', '', '', '', r[3], r[4]); t = self.sample_city(c, hh, 'temp')
            if self.which == 'precip': v = self.sample_city(c, hh, 'precip'); col = pcol(v, t); txt = tf(t)
            elif self.which == 'temp': v = t; col = self.tcls[int(np.clip(np.searchsorted(TE, t), 0, len(self.tcls) - 1))][:3]; txt = tf(t)
            else: v = self.sample_city(c, hh, 'wind'); col = W_C[int(np.clip(np.searchsorted(W_LEV, v, side='right') - 1, 0, len(W_C) - 1))]; txt = f"{v:.0f}"
            rgb = np.array(matplotlib.colors.to_rgb(col)); ink = 'white' if (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) < 0.62 else '#14233a'
            self.bd_c[k].set_text(txt); self.bd_c[k].set_color(ink); self.bd_c[k].get_bbox_patch().set_facecolor(rgb)
            for k2, bar, vt in self.bd_rows:
                if k2 != k: continue
                if self.which == 'precip': fr = min(1.0, v / 5.0); vt.set_text((f"{v:.1f}".replace('.', ',') if v >= 0.1 else '—') + f"  {tf(t)}")
                elif self.which == 'temp': fr = float(np.clip((t + 20) / 50, 0.02, 1)); vt.set_text(tf(t))
                else: fr = min(1.0, v / 20.0); vt.set_text(f"{v:.0f} {ws}")
                bar.set_width(0.045 * max(fr, 0.01)); bar.set_facecolor(rgb)
        return
        x = self.local(hh); self.bd_when.set_text(f"{WD[self.L][x.weekday()]}, {x.day:02d}.{x.month:02d} · {x.hour:02d}:00")
        self.bd_day.set_text({'ru': 'ташкентское время', 'uz': 'Toshkent vaqti', 'en': 'Tashkent time'}[self.L] + f" · +{hh - self.h0:.0f} ч" if self.L == 'ru' else {'ru': '', 'uz': 'Toshkent vaqti', 'en': 'Tashkent time'}[self.L] + f" · +{hh - self.h0:.0f} h")

    def legend(self):
        F, X = self.fig, self.X; Y = self.lay
        if Y.get('legbox') and self.which not in ('wind', 'temp', 'precip'): bx = Y['legbox']; F.add_artist(plt.Rectangle((bx[0], bx[1]), bx[2], bx[3], transform=F.transFigure, fc='white', ec='#14233a22', alpha=0.93, zorder=2))
        ax = F.add_axes(Y['leg']); ax.set_zorder(4); ax.set_xticks([]); ax.set_yticks([]); [s.set_visible(False) for s in ax.spines.values()]
        if self.which in ('precip', 'temp', 'wind', 'pressure') and (Y.get('legbox') or Y.get('strip') or Y.get('tchart') or Y.get('board')) and (Y.get('vleg') or not CLOUDS) and Y.get('chart') is None:
            ax.remove(); (self.legend_panel() if Y.get('board') else self.legend_vert() if Y.get('vleg') else self.legend_world()); return
        if self.which == 'pressure':   # the pressure: blue = high (anticyclone), red = low (cyclone); the isobars every 4 hPa
            ax.remove(); from matplotlib.patches import Rectangle as Rc
            F.add_artist(Rc((0, 0), 1, 0.1, transform=F.transFigure, fc='white', ec='none', zorder=1))
            vt = self.W < self.H; x0, w = (0.04, 0.92) if vt else (0.02, 0.40); yb = 0.012 if vt else 0.018; s_ = 1.25 if vt else 1.0
            lax = F.add_axes([x0, yb + 0.014, w, 0.014]); lax.set_zorder(4); lax.imshow(np.linspace(0, 1, 512)[None, :], cmap=P_CMAP, aspect='auto', extent=(980, 1050, 0, 1)); lax.axis('off')
            for v in range(980, 1051, 10): F.text(x0 + w * (v - 980) / 70, yb + 0.004, str(v) + (' гПа' if v == 1050 and self.L == 'ru' else ' gPa' if v == 1050 and self.L == 'uz' else ' hPa' if v == 1050 else ''), fontsize=10 * s_, color='#2b3a4d', ha='center' if v < 1050 else 'right', va='center')
            HL = {'ru': ('Н', 'В', 'циклон', 'антициклон', 'путь центра'), 'uz': ('P', 'Y', 'siklon', 'antisiklon', 'markaz yo‘li'), 'en': ('L', 'H', 'cyclone', 'anticyclone', 'path')}[self.L]
            ky = yb + 0.052
            for k, (ch, col, txt) in enumerate(((HL[0], '#d23a3a', HL[2]), (HL[1], '#2f62d9', HL[3]))):
                x = x0 + 0.012 + k * w * 0.36; F.text(x, ky, ch, fontsize=14 * s_, fontweight='bold', color='white', ha='center', va='center', bbox=dict(boxstyle='circle,pad=0.22', fc=col, ec='white', lw=1.6))
                F.text(x + 0.016 * (1.6 if vt else 1), ky, txt, fontsize=12 * s_, color='#2b3a4d', va='center')
            xp = x0 + w * 0.74; F.add_artist(plt.Line2D([xp, xp + 0.03 * (1.6 if vt else 1)], [ky, ky], transform=F.transFigure, color='#555', lw=2.4)); F.text(xp + 0.036 * (1.6 if vt else 1), ky, HL[4], fontsize=12 * s_, color='#2b3a4d', va='center')
            return
        if self.which == 'wind':
            ax.remove(); from matplotlib.patches import Rectangle as Rc
            bx = (0.014, 0.018, 0.40, 0.15); F.add_artist(Rc(bx[:2], bx[2], bx[3], transform=F.transFigure, fc='white', ec='#14233a22', alpha=0.95, zorder=2))
            x0, w, y, h = 0.026, 0.376, 0.083, 0.022; n = 10; bw = w / n  # the gradient on a scale of 0–26 m/s, the class edges as ticks
            lax = F.add_axes([x0, y, w, h]); lax.set_zorder(4); lax.imshow(np.linspace(0, 1, 512)[None, :], cmap=W_CMAP, aspect='auto', extent=(0, W_MAX, 0, 1)); lax.set_xlim(0, W_MAX); lax.axis('off')
            for v in W_LEV[1:-1]: lax.axvline(v, color='white', lw=1.0, alpha=0.9)
            for v in W_LEV: F.text(x0 + w * v / W_MAX, y - 0.006, f'{v}', fontsize=11, color='#2b3a4d', ha='center', va='top', zorder=3)
            bw = w / W_MAX
            F.text(x0 + w, y - 0.006, 'm/s' if self.L != 'ru' else 'м/с', fontsize=10, color='#5b6b7e', ha='right', va='top', zorder=3) if False else None
            G = {'ru': ['слабый', 'умеренный', 'сильный', 'очень сильный', 'шторм'], 'uz': ['kuchsiz', 'mo‘tadil', 'kuchli', 'juda kuchli', 'bo‘ron'], 'en': ['light', 'moderate', 'strong', 'very strong', 'storm']}[self.L]
            for (a_, b_), nm in zip([(0, 6), (6, 10), (10, 15), (15, 22), (22, 26)], G):  # the groups: 0–6, 6–10, 10–15, 15–22, 22+ m/s
                xa, xb = x0 + a_ * bw, x0 + b_ * bw; F.add_artist(Rc((xa + 0.002, y - 0.034), xb - xa - 0.004, 0.0025, transform=F.transFigure, fc='#14233a55', ec='none', zorder=3))
                F.text((xa + xb) / 2, y - 0.04, nm, fontsize=10.5, color='#2b3a4d', ha='center', va='top', zorder=3)
            F.text(x0, y + h + 0.012, X['wu'].split(' · ')[0], fontsize=13, fontweight='bold', color='#14233a', va='bottom', zorder=3)
            F.text(x0 + w, y + h + 0.012, {'ru': 'линии — границы классов', 'uz': 'chiziqlar — sinf chegaralari', 'en': 'lines: class boundaries'}[self.L], fontsize=10.5, color='#5b6b7e', ha='right', va='bottom', zorder=3)
        elif self.which == 'temp' and Y.get('legbox'):  # the one legend of the project (tools/legend_bar.py): cold ◄ the temperature ► hot, the map's own gradient
            ax.remove(); import legend_bar as LB
            LB.bar(F, 0.026, 0.05, 0.376, 0.022, cmap=t_steps_cmap(), vmin=T_MIN, vmax=T_MAX, ticks=[-30, -20, -10, 0, 10, 20, 30, 40], lo=X['cold'], mid=X['tu'].replace(', °C', ' (°C)'), hi=X['hot'],
                   fmt=lambda v: (f'+{v}' if v > 0 else str(v).replace('-', '−')), card=(0.014, 0.018, 0.40, 0.11), z=10)
        elif self.which == 'temp':
            ax.imshow(np.linspace(0, 1, 256)[None, :], cmap=t_steps_cmap(), aspect='auto', extent=(T_MIN, T_MAX, 0, 1)); ax.set_xlim(T_MIN, T_MAX)
            for v in range(-30, 43, 10):
                F.text(Y['leg'][0] + Y['leg'][2] * (v - T_MIN) / (T_MAX - T_MIN), Y['leg_lab'], f'{v:+d}'.replace('+0', '0') if v else '0', fontsize=11.5, color='#2b3a4d', ha='center', va='center')
            F.text(Y['leg_cap'][0], Y['leg_cap'][1], X['tu'], fontsize=12.5, color='#2b3a4d', va='bottom')
        elif Y.get('legbox'):  # precipitation: two bars (rain, snow), the same classes as the map, little ◄ the 3-hour total ► a lot
            ax.remove(); import legend_bar as LB
            F.patches.append(matplotlib.patches.FancyBboxPatch((0.014, 0.018), 0.40, 0.15, boxstyle='round,pad=0,rounding_size=0.006', transform=F.transFigure, fc='#ffffffee', ec='#14233a1f', lw=1, zorder=10))
            rc = [matplotlib.colors.to_hex(c[:3]) for c in RAIN_L]; sc = [matplotlib.colors.to_hex(c[:3]) for c in SNOW_L]
            LB.bar(F, 0.026 + 0.05, 0.098, 0.326, 0.018, colors=rc, ticks=[], lo=X['little'], mid=X['pu'], hi=X['alot'], arrows=False, z=10, fs=10)
            LB.bar(F, 0.026 + 0.05, 0.05, 0.326, 0.018, colors=sc, ticks=[], arrows=False, z=10, fs=10, fmt=lambda v: f'{v:g}'.replace('.', ','))
            F.text(0.026, 0.107, X['rain'], fontsize=11.5, fontweight='bold', color='#14233a', va='center', zorder=12); F.text(0.026, 0.059, X['snow'], fontsize=11.5, fontweight='bold', color='#14233a', va='center', zorder=12)
            mm_cells(F, 0.076, 0.326, 0.098, 0.018, RAIN_L, fs=7); mm_cells(F, 0.076, 0.326, 0.05, 0.018, SNOW_L, fs=7); F.text(0.402, 0.034, {'ru': 'в мм за 3 часа', 'uz': '3 soatda, mm', 'en': 'mm per 3 h'}[self.L], fontsize=10, color='#5b6b7e', ha='right', va='center', zorder=12)
        else:
            n = len(P_LEV) - 1; ax.set_xlim(0, n); ax.set_ylim(0, 2)
            for i in range(n):
                ax.add_patch(plt.Rectangle((i, 1.05), 1, 0.95, fc=RAIN_L[min(i, len(RAIN_L) - 1)][:3], ec='none', alpha=1)); ax.add_patch(plt.Rectangle((i, 0), 1, 0.95, fc=SNOW_L[min(i, len(SNOW_L) - 1)][:3], ec='none', alpha=1))
            for i, v in enumerate(P_LEV): F.text(Y['leg'][0] + Y['leg'][2] * i / n, Y['leg_lab'], f'{v:g}', fontsize=11.5, color='#2b3a4d', ha='center', va='center')
            F.text(Y['leg_cap'][0], Y['leg_cap'][1], X['pu'], fontsize=12.5, color='#2b3a4d', va='bottom'); F.text(Y['leg_right'][0], Y['leg_right'][1], f"{X['rain']} ▲  {X['snow']} ▼", fontsize=11.5, color='#5b6b7e', ha='right', va='bottom')
            for i in range(n):   # the millimetres inside both rows
                for yy, L_ in ((1.525, RAIN_L), (0.475, SNOW_L)):
                    c = np.array(L_[min(i, len(L_) - 1)][:3]); ink = '#ffffff' if (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) < 0.55 else '#14233a'
                    ax.text(i + 0.5, yy, f"{P_LEV[i]:g}–{P_LEV[i + 1]:g}".replace('.', ','), fontsize=8.5, color=ink, ha='center', va='center', fontweight='bold')

    def legend_pro(self):
        """the world: a legend band under the map — equal boxes in the map's own colours (drawn over the land colour, as on the map), the class edges under the joints"""
        F, X = self.fig, self.X; from matplotlib.patches import Rectangle as Rc
        F.add_artist(Rc((0, 0), 1, 0.1, transform=F.transFigure, fc='white', ec='none', zorder=1)); F.add_artist(Rc((0, 0.1), 1, 0.0015, transform=F.transFigure, fc='#14233a22', ec='none', zorder=2))
        land = np.array(rgba('#f3f0e8'))
        over = lambda c: tuple(c[:3] * c[3] + land[:3] * (1 - c[3]))
        if self.which == 'temp':
            cols = [tuple(c) for c in self.tcls]; cols = [over(np.array(list(c[:3]) + [0.92])) for c in cols]; n = len(cols); x0, w, y, h = 0.27, 0.70, 0.045, 0.03; bw = w / n
            for i, c in enumerate(cols): F.add_artist(Rc((x0 + i * bw + 0.0006, y), bw - 0.0012, h, transform=F.transFigure, fc=c, ec='none', zorder=3))
            for i, v in enumerate(TE): F.text(x0 + (i + 1) * bw, y - 0.008, (f'+{v}' if v > 0 else str(v).replace('-', '−')), fontsize=11, color='#2b3a4d', ha='center', va='top', zorder=3)
            F.text(0.02, 0.06, X['tu'], fontsize=14, fontweight='bold', color='#14233a', va='center', zorder=3); None
        elif CLOUDS:  # the 7-day radar: precipitation (rain / snow), the cloud veil, the ECMWF chart line — the legend of an ECMWF chart
            n = len(P_LEV) - 1; x0, w = 0.205, 0.50; bw = w / n
            F.text(0.02, 0.072, X['pu'], fontsize=14, fontweight='bold', color='#14233a', va='center', zorder=3)
            F.text(0.02, 0.046, {'ru': 'ECMWF IFS · осадки за 3 часа', 'uz': 'ECMWF IFS · 3 soatlik yog‘in', 'en': 'ECMWF IFS · 3-hour precipitation'}[self.L], fontsize=10.5, color='#5b6b7e', va='center', zorder=3)
            F.text(x0, 0.087, X['little'], fontsize=10.5, color='#2f7de0', ha='left', va='bottom', zorder=3); F.text(x0 + w, 0.087, X['alot'], fontsize=10.5, color='#d11a6a', ha='right', va='bottom', zorder=3)
            for r_, (cols, yy, nm) in enumerate(((RAIN_L, 0.060, X['rain']), (SNOW_L, 0.034, X['snow']))):
                for i in range(n): F.add_artist(Rc((x0 + i * bw + 0.0006, yy), bw - 0.0012, 0.022, transform=F.transFigure, fc=over(cols[min(i, len(cols) - 1)]), ec='none', zorder=3))
                F.text(x0 - 0.006, yy + 0.011, nm + ', ' + {'ru': 'мм', 'uz': 'mm', 'en': 'mm'}[self.L], fontsize=11.5, fontweight='bold', color='#14233a', ha='right', va='center', zorder=3); mm_cells(F, x0, w, yy, 0.022, [over(c) for c in cols], fs=8.5, z=4)
            for i, v in enumerate(P_LEV): F.text(x0 + i * bw, 0.030, f'{v:g}', fontsize=10.5, color='#2b3a4d', ha='center', va='top', zorder=3)
            cx0, cw = 0.755, 0.225; cl = {'ru': 'Облачность, %', 'uz': 'Bulutlilik, %', 'en': 'Cloud cover, %'}[self.L]
            F.text(cx0 + cw / 2, 0.087, cl, fontsize=11.5, fontweight='bold', color='#14233a', ha='center', va='bottom', zorder=3)
            lv = [30, 50, 70, 90, 100]; vc = np.array(CLOUD_RGB)
            for i in range(len(lv) - 1):
                a_ = ((lv[i] + lv[i + 1]) / 2 - 30) / 70 * 0.55; c_ = tuple(vc * a_ + land[:3] * (1 - a_))
                F.add_artist(Rc((cx0 + i * cw / 4 + 0.0006, 0.047), cw / 4 - 0.0012, 0.026, transform=F.transFigure, fc=c_, ec='#14233a22', lw=0.5, zorder=3))
            for i, v in enumerate(lv): F.text(cx0 + i * cw / 4, 0.043, str(v), fontsize=10.5, color='#2b3a4d', ha='center', va='top', zorder=3)
            self.ecl = F.text(0.14, 0.925, '', fontsize=10.5, color='#5b6b7e', ha='left', va='center', zorder=21)
        else:
            n = len(P_LEV) - 1; x0, w = 0.27, 0.62; bw = w / n
            for r_, (cols, yy, nm) in enumerate(((RAIN_L, 0.058, X['rain']), (SNOW_L, 0.03, X['snow']))):
                for i in range(n): F.add_artist(Rc((x0 + i * bw + 0.0006, yy), bw - 0.0012, 0.024, transform=F.transFigure, fc=over(cols[min(i, len(cols) - 1)]), ec='none', zorder=3))
                F.text(x0 - 0.008, yy + 0.012, nm + ', ' + {'ru': 'мм', 'uz': 'mm', 'en': 'mm'}[self.L], fontsize=12, fontweight='bold', color='#14233a', ha='right', va='center', zorder=3); mm_cells(F, x0, w, yy, 0.024, [over(c) for c in cols], fs=9, z=4)
            for i, v in enumerate(P_LEV): F.text(x0 + i * bw, 0.022, f'{v:g}', fontsize=11, color='#2b3a4d', ha='center', va='top', zorder=3)
            F.text(0.02, 0.06, X['pu'], fontsize=14, fontweight='bold', color='#14233a', va='center', zorder=3); F.text(x0 + w + 0.008, 0.01, 'mm', fontsize=11, color='#5b6b7e', va='bottom', zorder=3) if False else None

    def meteo_setup(self, city='tas'):
        """a BBC-style meteogram of one city for the whole film, 3-hour steps: on top the clouds as a grey band, the temperature as a thick line in the
        map's own 4 °C class colours with the day's highs and lows, under it rain (blue) and snow (violet) bars, at the bottom the wind as arrows with its speed;
        the nights shaded; a white cursor walks with the map"""
        from matplotlib.collections import LineCollection
        fs = self.lay.get('mfs', 1.0)
        F, X, Y = self.fig, self.X, self.lay; c = next(x for x in CITIES if x[0] == city); d = self.d
        x0, y0, w, h = Y['chart']; F.add_artist(plt.Rectangle((x0 - 0.07, y0 - 0.03), w + 0.095, h + 0.07, transform=F.transFigure, fc='white', ec='#14233a22', zorder=1))
        hs = np.arange(0, self.n + 0.01, 3.0); hh = self.h0 + hs
        T = np.array([self.sample_city(c, t, 'temp') for t in hh]); P = np.array([self.sample_city(c, t, 'precip') for t in hh])
        xg = (c[4] - d.lon[0]) / RES; yg = (d.lat[0] - c[5]) / RES
        UV = [d.wind(t) for t in hh]; U = np.array([float(map_coordinates(u, [[yg], [xg]], order=1, mode='nearest')[0]) for u, _ in UV]); V = np.array([float(map_coordinates(v, [[yg], [xg]], order=1, mode='nearest')[0]) for _, v in UV])
        C = np.array([float(map_coordinates(d.cloud(t), [[yg], [xg]], order=1, mode='nearest')[0]) for t in hh]) if getattr(d, 'C', None) is not None else None
        SN = np.array([bool(map_coordinates(d.snowy(t, d.temp(t)).astype(np.float32), [[yg], [xg]], order=0, mode='nearest')[0] > 0.5) for t in hh])
        self.mT = (hs, T)
        # the panels: clouds (8 %), temperature (52 %), precipitation (22 %), wind (18 %)
        def axs(b, hgt):
            a = F.add_axes([x0, y0 + h * b, w, h * hgt]); a.set_xlim(0, self.n); a.set_facecolor('none'); [s_.set_visible(False) for s_ in a.spines.values()]; a.set_xticks([]); a.set_yticks([]); a.set_zorder(3); return a
        ac, at, ap, aw = axs(0.90, 0.10), axs(0.36, 0.52), axs(0.17, 0.18), axs(0.0, 0.15)
        for k in range(len(hs)):   # the nights: 18–06 local
            l = self.local(hh[k]).hour
            if l >= 18 or l < 6:
                for a in (at, ap): a.axvspan(hs[k] - 1.5, hs[k] + 1.5, color='#14233a', alpha=0.05, lw=0, zorder=0)
        if C is not None:
            ac.set_ylim(0, 1)
            for k in range(len(hs)): ac.add_patch(plt.Rectangle((hs[k] - 1.5, 0.1), 3, 0.8, color=(0.45, 0.5, 0.58, float(np.clip(C[k] / 100, 0, 1)) * 0.85), lw=0))
            ac.text(-0.5, 0.5, {'ru': 'облака', 'uz': 'bulut', 'en': 'clouds'}[self.L], fontsize=10 * fs, color='#5b6b7e', ha='right', va='center')
        lo, hi = np.floor(T.min() / 2) * 2 - 3, np.ceil(T.max() / 2) * 2 + 3; at.set_ylim(lo, hi)
        for v in range(int(lo), int(hi) + 1):
            if v % 4 == 0: at.axhline(v, color='#14233a', alpha=0.10 if v else 0.35, lw=0.8 if v else 1.4, zorder=1); at.text(-0.5, v, f"{v:+d}°".replace('+0', '0').replace('-', '−'), fontsize=10.5 * fs, color='#5b6b7e', ha='right', va='center')
        xs = np.linspace(0, self.n, 400); ts = np.interp(xs, hs, T); seg = np.stack([np.c_[xs[:-1], ts[:-1]], np.c_[xs[1:], ts[1:]]], 1)
        cols = self.tcls[np.digitize((ts[:-1] + ts[1:]) / 2, TE)]; cols[:, 3] = 1
        at.add_collection(LineCollection(seg, colors=cols, linewidths=5.5 * fs, capstyle='round', zorder=3))
        at.add_collection(LineCollection(seg, colors='white', linewidths=8.5 * fs, capstyle='round', zorder=2))
        days = {}
        for k in range(len(hs)): days.setdefault(self.local(hh[k]).date(), []).append(k)
        for di, (dd, ks) in enumerate(days.items()):   # the day's high and low on the line (15 days: every other day)
            if self.n > 200 and di % 2: continue
            kx = max(ks, key=lambda k: T[k]); kn = min(ks, key=lambda k: T[k])
            for kk, va, off in ((kx, 'bottom', 0.9), (kn, 'top', -0.9)):
                if 0 < hs[kk] < self.n: at.text(hs[kk], T[kk] + off, (f"{round(T[kk]):+d}°".replace('+0', '0').replace('-0°', '0°').replace('-', '−')), fontsize=12 * fs, fontweight='bold', color='#14233a', ha='center', va=va, zorder=4,
                                                bbox=dict(boxstyle='round,pad=0.18', fc='white', ec='none', alpha=0.85))
        pm = max(2.0, P.max() * 1.25); ap.set_ylim(0, pm)
        for k in range(len(hs)):
            if P[k] >= 0.05: ap.add_patch(plt.Rectangle((hs[k] - 1.2, 0), 2.4, P[k], color='#7d53d9' if SN[k] else '#2f7de0', lw=0, zorder=3))
            if P[k] >= 0.5 and self.n <= 200: ap.text(hs[k], P[k] + pm * 0.04, f"{P[k]:.1f}".replace('.', ',' if self.L == 'ru' else '.'), fontsize=9.5 * fs, color='#14233a', ha='center', va='bottom')
        ap.axhline(0, color='#14233a', alpha=0.3, lw=1); ap.text(-0.5, pm * 0.5, {'ru': 'мм/3ч', 'uz': 'mm/3s', 'en': 'mm/3h'}[self.L], fontsize=10 * fs, color='#5b6b7e', ha='right', va='center')
        aw.set_ylim(0, 1); S = np.hypot(U, V); step = 2 if self.n <= 80 else 4 if self.n <= 200 else 8
        for k in range(0, len(hs), step):   # the wind: an arrow where it blows to, the speed under it, coloured by its class
            col = W_L[int(np.clip(np.digitize(S[k], W_LEV) - 1, 0, len(W_L) - 1))]; col = tuple(col[:3] * 0.75)
            aw.annotate('', xy=(hs[k] + U[k] / max(S[k], 0.1) * 0.9 * step / 2, 0.62 + V[k] / max(S[k], 0.1) * 0.22), xytext=(hs[k] - U[k] / max(S[k], 0.1) * 0.9 * step / 2, 0.62 - V[k] / max(S[k], 0.1) * 0.22),
                        arrowprops=dict(arrowstyle='-|>', color=col, lw=2.2, mutation_scale=12 * fs), zorder=3)
            aw.text(hs[k], 0.12, f"{S[k]:.0f}", fontsize=9.5 * fs, color='#14233a', ha='center', va='center')
        aw.text(-0.5, 0.4, {'ru': 'ветер, м/с', 'uz': 'shamol, m/s', 'en': 'wind, m/s'}[self.L], fontsize=10 * fs, color='#5b6b7e', ha='right', va='center')
        for dd, ks in days.items():   # the days along the bottom, the midnights as lines
            k0 = ks[0]; xm = np.mean([hs[k] for k in ks])
            if hs[k0] > 0: [a.axvline(hs[k0] - 1.5, color='#14233a', alpha=0.25, lw=1, zorder=1) for a in (at, ap, aw)]
            lab = f"{WD[self.L][dd.weekday()]} {dd.day:02d}.{dd.month:02d}" if self.n <= 80 else f"{ {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], 'en': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']}[self.L][dd.weekday()]} {dd.day}"   # 7 days: short names
            if 0 <= xm <= self.n and len(ks) >= (3 if self.n <= 80 else 5): F.text(x0 + w * xm / self.n, Y['day_y'], lab, fontsize=12.5 * fs, fontweight='bold', color='#14233a', ha='center', va='center')
        nm = c[1 + ['ru', 'uz', 'en'].index(self.L)]
        if Y.get('only'): F.text(x0, y0 + h + 0.012, {'ru': 'облака · температура · осадки · ветер', 'uz': 'bulut · harorat · yog‘in · shamol', 'en': 'clouds · temperature · precipitation · wind'}[self.L], fontsize=13 * fs, fontweight='bold', color='#14233a', va='bottom')
        else: F.text(x0, y0 + h + 0.012, f"{nm} · " + {'ru': 'метеограмма: облака, температура, осадки, ветер', 'uz': 'meteogramma: bulut, harorat, yog‘in, shamol', 'en': 'meteogram: clouds, temperature, precipitation, wind'}[self.L],
               fontsize=14 * fs, fontweight='bold', color='#14233a', va='bottom')
        self.cur = at.axvline(0, color='#ff7a1a', lw=2.6, zorder=5); self.cur2 = [a.axvline(0, color='#ff7a1a', lw=2.0, alpha=0.6, zorder=5) for a in (ap, aw, ac)]
        self.tdot = at.plot([0], [T[0]], 'o', ms=11 * fs, color='white', mec='#ff7a1a', mew=3, zorder=6)[0]

    def chart_setup(self):
        F, X = self.fig, self.X; Y = self.lay; ax = self.cax = F.add_axes(Y['chart']); ax.set_facecolor('#0e1620'); [s.set_visible(False) for s in ax.spines.values()]
        hrs = np.arange(0, self.n + 1); self.hrs = hrs; self.series = {}
        sel = [c for c in CITIES if c[6]]
        for k, c in enumerate(sel):
            ys = np.array([self.sample_city(c, self.h0 + h, self.which if self.which in ('precip', 'wind') else 'temp') for h in hrs])
            self.series[c[0]] = ys; ax.plot(hrs, ys, color=CCOL[k], lw=2.0, solid_joinstyle='round', alpha=0.95, drawstyle='steps-post' if self.which == 'precip' else 'default', zorder=3)
        allv = np.concatenate(list(self.series.values())); lo, hi = (0, max(1.0, np.nanmax(allv) * 1.15)) if self.which == 'precip' else (np.nanmin(allv) - 2, np.nanmax(allv) + 2)
        ax.set_xlim(0, self.n); ax.set_ylim(lo, hi); ax.grid(axis='y', color='#ffffff22', lw=0.8); ax.tick_params(axis='y', labelsize=10.5, colors='#9fb0c3', length=0, pad=4); ax.tick_params(axis='x', length=0)
        # day ticks at local midnight
        ticks, labs = [], []
        for h in hrs:
            l = self.local(self.h0 + h)
            if l.hour == 0 and h > 0: ax.axvline(h, color='#ffffff30', lw=1, zorder=1); ticks.append(h)
        x_lab = [(0, self.local(self.h0))] + [(h, self.local(self.h0 + h)) for h in ticks]
        for h, l in x_lab: F.text(Y['chart'][0] + Y['chart'][2] * (h / self.n) + 0.006 * 1080 / self.W, Y['day_y'], f"{WD[self.L][l.weekday()]} {l.day:02d}.{l.month:02d}", fontsize=11.5, color='#2b3a4d', ha='left', va='center')
        F.text(0.075, 0.152, X['chart_p'] if self.which == 'precip' else X['chart_t'], fontsize=11.5, color='#5b6b7e', va='bottom') if False else None
        F.text(Y['chart_cap'][0], Y['chart_cap'][1], X['chart_p'] if self.which == 'precip' else X['chart_t'], fontsize=12.5, color='#2b3a4d', va='bottom')
        self.cur = ax.axvline(0, color='white', lw=2.2, zorder=5); self.dots = [ax.plot([0], [0], 'o', ms=6.5, color=CCOL[k], mec='white', mew=1.2, zorder=6)[0] for k in range(len(sel))]
        # the city key
        x = Y['key'][0]; kw = Y['key'][2]; sc = 1080 / self.W
        for k, c in enumerate(sel):
            nm = c[1 + ['ru', 'uz', 'en'].index(self.L)]
            F.text(x, Y['key'][1], '●', fontsize=13, color=CCOL[k], va='center'); F.text(x + 0.02 * sc, Y['key'][1], nm, fontsize=12, color='#dfe7f0', va='center'); x += 0.02 * sc + kw * (len(nm) + 3)

    def days_setup(self):
        """the days along the bottom (20.12.2026, the owner: «the dynamics below by days»): a cell per day with its name, the passing day fills with orange as the film runs"""
        F, Y = self.fig, self.lay; x0, y0, w, h = Y['strip']; from matplotlib.patches import FancyBboxPatch as FB
        days = []; k = 0.0
        while k <= self.n:
            dd = self.local(self.h0 + k).date()
            if not days or days[-1][0] != dd: days.append([dd, k, k])
            days[-1][2] = min(self.n, k + 1); k += 1
        n = len(days); cw = w / n; self.dstrip = []
        F.add_artist(FB((x0 - 0.006, y0 - 0.008), w + 0.012, h + 0.016, boxstyle='round,pad=0,rounding_size=0.008', transform=F.transFigure, fc='#ffffffee', ec='#14233a22', zorder=30))
        full = cw * self.W > 150
        for i, (dd, a, b) in enumerate(days):
            bg = FB((x0 + i * cw + 0.002, y0), cw - 0.004, h, boxstyle='round,pad=0,rounding_size=0.005', transform=F.transFigure, fc='#eef1f5', ec='none', zorder=31); F.add_artist(bg)
            fill = plt.Rectangle((x0 + i * cw + 0.002, y0), 0, h, transform=F.transFigure, fc='#ff8a3d', ec='none', alpha=0.9, zorder=32); F.add_artist(fill)
            nm = WD[self.L][dd.weekday()] if full else {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], 'en': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']}[self.L][dd.weekday()]
            t1 = F.text(x0 + (i + 0.5) * cw, y0 + h * 0.64, nm, fontsize=12.5 if full else 11, fontweight='bold', color='#14233a', ha='center', va='center', zorder=33)
            t2 = F.text(x0 + (i + 0.5) * cw, y0 + h * 0.27, f"{dd.day:02d}.{dd.month:02d}", fontsize=10.5, color='#5b6b7e', ha='center', va='center', zorder=33)
            self.dstrip.append((a, b, bg, fill, t1, t2, x0 + i * cw + 0.002, cw - 0.004))

    def tchart_setup(self):
        """Tashkent under the map for 7 and 15 days: bars every 3 h (precipitation in mm, or the pressure for the cyclones video) and the temperature line,
        the full weekday and the date under each day, an orange frame on the current 3 hours (20.12.2026, the owner: «такая штука внизу»)"""
        F, Y = self.fig, self.lay; x0, y0, w, h = Y['tchart']; from matplotlib.patches import FancyBboxPatch as FB
        pw = self.which == 'pressure'; tw = self.which == 'temp'; ww = self.which == 'wind'; d = self.d
        F.add_artist(FB((x0 - 0.012, y0 - 0.034), w + 0.022, h + 0.064, boxstyle='round,pad=0,rounding_size=0.008', transform=F.transFigure, fc='#ffffffee', ec='#14233a22', zorder=30))
        cap = ({'ru': 'Ташкент: давление (столбики, гПа) и температура (линия)', 'uz': 'Toshkent: bosim (ustunlar, gPa) va harorat (chiziq)', 'en': 'Tashkent: pressure (bars, hPa) and temperature (line)'} if pw else
               {'ru': 'Ташкент: температура воздуха каждые 3 часа, °C · максимум и минимум дня', 'uz': 'Toshkent: har 3 soatdagi havo harorati, °C · kun maksimumi va minimumi', 'en': 'Tashkent: air temperature every 3 h, °C · daily high and low'} if tw else
               {'ru': 'Ташкент: ветер каждые 3 часа, м/с (столбики) и куда дует (стрелки)', 'uz': 'Toshkent: har 3 soatdagi shamol, m/s (ustunlar) va yo‘nalishi (strelkalar)', 'en': 'Tashkent: wind every 3 h, m/s (bars) and direction (arrows)'} if ww else
               {'ru': 'Ташкент: осадки за 3 часа (столбики, мм) и температура (линия)', 'uz': 'Toshkent: 3 soatlik yog‘in (ustunlar, mm) va harorat (chiziq)', 'en': 'Tashkent: precipitation per 3 h (bars, mm) and temperature (line)'})[self.L]
        F.text(x0, y0 + h + 0.016, cap, fontsize=12.5, fontweight='bold', color='#14233a', va='center', zorder=33)
        ax = F.add_axes([x0 + 0.022, y0, w - 0.022, h]); ax.set_zorder(33); ax.set_facecolor('none')
        x = (TAS[0] - d.lon[0]) / RES; y = (d.lat[0] - TAS[1]) / RES
        at = lambda a: float(map_coordinates(a, [[y], [x]], order=1, mode='nearest')[0])
        ks = np.arange(0, self.n + 0.01, 3.0); T = np.array([at(d.temp(self.h0 + k)) for k in ks])
        S = T   # the series the line, the dot and the label follow
        if tw:   # 21.12.2026, the owner: «в динамике температуры снизу должна быть динамика температуры, а не осадков»
            tlo_, thi_ = np.floor(T.min() / 2) * 2 - 2, np.ceil(T.max() / 2) * 2 + 3
            cols = [self.tcls[int(np.clip(np.searchsorted(TE, t), 0, len(self.tcls) - 1))][:3] for t in T]
            ax.bar(ks + 1.5, T - tlo_, bottom=tlo_, width=2.6, color=cols, alpha=0.9, zorder=2); ax.set_ylim(tlo_, thi_)
            if tlo_ < 0 < thi_: ax.axhline(0, color='#14233a', lw=0.9, alpha=0.45, zorder=3)
            tk = sorted({int(tlo_ + 2), 0 if tlo_ < 0 < thi_ else int(tlo_ + 2), int(thi_ - 3)}); ax.set_yticks(tk); ax.set_yticklabels([f"{v:+d}°".replace('+0°', '0°').replace('-', '−') for v in tk], fontsize=9.5, color='#8091a4')
        elif ww:   # the wind: the speed in its class colour, the arrows where it blows to
            U_ = np.array([at(d.wind(self.h0 + k)[0]) for k in ks]); V_ = np.array([at(d.wind(self.h0 + k)[1]) for k in ks]); S = np.hypot(U_, V_)
            top = max(8.0, float(np.ceil(S.max() / 2) * 2 + 3))
            cols = [W_C[int(np.clip(np.searchsorted(W_LEV, v, side='right') - 1, 0, len(W_C) - 1))] for v in S]
            ax.bar(ks + 1.5, np.maximum(S, top * 0.015), width=2.6, color=cols, zorder=2); ax.set_ylim(0, top)
            st = max(2, int(round(len(ks) / 28)))
            for i in range(0, len(ks), st):
                sp_ = max(S[i], 0.1); ax.annotate('', xy=(ks[i] + 1.5 + U_[i] / sp_ * self.n * 0.006, top * 0.9 + V_[i] / sp_ * top * 0.06), xytext=(ks[i] + 1.5 - U_[i] / sp_ * self.n * 0.006, top * 0.9 - V_[i] / sp_ * top * 0.06),
                            arrowprops=dict(arrowstyle='-|>', color='#14233a', lw=1.3, mutation_scale=9), zorder=4)
            ax.set_yticks([0, top // 2, top]); ax.set_yticklabels(['0', f"{top // 2:g}", f"{top:g}"], fontsize=9.5, color='#8091a4')
        elif pw:
            V = np.array([at(d.pres(self.h0 + k)) for k in ks]); lo = min(1000, np.floor(V.min() / 5) * 5 - 5); hi = max(lo + 20, np.ceil(V.max() / 5) * 5 + 3)
            cols = [P_CMAP(float(np.clip((v - 980) / 70, 0, 1))) for v in V]; ax.bar(ks + 1.5, V - lo, bottom=lo, width=2.6, color=cols, zorder=2); ax.set_ylim(lo, hi)
            tk = [lo, (lo + hi) // 10 * 5 if False else None]; tk = list(np.linspace(lo, hi, 3).round()); ax.set_yticks(tk); ax.set_yticklabels([f"{v:.0f}" for v in tk], fontsize=9.5, color='#8091a4')
        else:
            V = np.array([max(0.0, at(d.prate(self.h0 + k + 1.5)) * 3.0) for k in ks]); top = max(2.0, float(np.ceil(V.max())))
            def col(v, t):
                L = SNOW_C if t <= 0.5 else RAIN_C; i = int(np.clip(np.searchsorted(P_LEV, v, side='right') - 1, 0, len(L) - 1)); return L[i][:7]
            cols = [col(v, t) if v >= 0.1 else '#e8edf3' for v, t in zip(V, T)]
            ax.bar(ks + 1.5, np.maximum(V, top * 0.015), width=2.6, color=cols, zorder=2); ax.set_ylim(0, top * 1.05)
            ax.set_yticks([0, top]); ax.set_yticklabels(['0', f"{top:g}"], fontsize=9.5, color='#8091a4')
        ax.set_xlim(0, self.n); ax.tick_params(length=0, pad=2); [sp.set_visible(False) for sp in ax.spines.values()]
        # the days: a line at midnight, the full name and the date under the middle of the day
        k = 0.0; days = []
        while k <= self.n:
            dd = self.local(self.h0 + k).date()
            if not days or days[-1][0] != dd: days.append([dd, k, k])
            days[-1][2] = min(self.n, k + 1); k += 1
        cw = w * self.W / max(1, len(days)); full = cw > 92; fs = 11.5 if cw > 140 else 10.5 if cw > 110 else 9.5 if cw > 70 else 8.5   # the weekday in full, as the owner asked, smaller on 15 days
        short = {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], 'en': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']}[self.L]
        for dd, a, b in days:
            if a > 0: ax.axvline(a, color='#d5dce5', lw=0.9, zorder=0)
            if b - a >= 6: ax.text((a + b) / 2, -0.1, f"{(WD[self.L] if full else short)[dd.weekday()]}\n{dd.day:02d}.{dd.month:02d}", transform=ax.get_xaxis_transform(), fontsize=fs, color='#5b6b7e', ha='center', va='top', linespacing=1.1)
        ax.set_xticks([])
        tx = ax.twinx(); tx.set_zorder(34); tlo, thi = S.min(), S.max(); pad = max(2, (thi - tlo) * 0.25)
        tx.plot(ks, S, color='#e0642a' if not ww else '#14233a', lw=2.2 if not ww else 1.4, alpha=1 if not ww else 0.0, zorder=6, solid_capstyle='round'); tx.set_xlim(0, self.n)
        tx.set_ylim(*(ax.get_ylim() if (tw or ww) else (tlo - pad, thi + pad)))
        tx.set_yticks([]); [sp.set_visible(False) for sp in tx.spines.values()]
        if tw:   # the high and the low of every day
            for dd, a, b in days:
                m_ = (ks >= a) & (ks < b)
                if m_.sum() < 3: continue
                i1 = np.where(m_)[0][np.argmax(T[m_])]; i0 = np.where(m_)[0][np.argmin(T[m_])]; f_ = lambda v: f"{v:+.0f}°".replace('+0°', '0°').replace('-0°', '0°').replace('-', '−')
                tx.text(ks[i1], T[i1] + (thi_ - tlo_) * 0.05, f_(T[i1]), fontsize=9.5, fontweight='bold', color='#c0392b', ha='center', va='bottom', zorder=7)
                tx.text(ks[i0], tlo_ + (thi_ - tlo_) * 0.03, f_(T[i0]), fontsize=9, fontweight='bold', color='#2f62d9', ha='center', va='bottom', zorder=7)
        self.tc = dict(ks=ks, T=S, unit=('wind' if ww else 'deg'), cur=ax.axvspan(0, 3, color='#ff8a3d', alpha=0.25, lw=0, zorder=1),
                       fr=ax.add_patch(plt.Rectangle((0, ax.get_ylim()[0]), 3, ax.get_ylim()[1] - ax.get_ylim()[0], fill=False, ec='#ff8a3d', lw=2, zorder=5)),
                       dot=tx.plot([0], [T[0]], 'o', ms=8, color='#e0642a', mec='white', mew=2, zorder=8)[0],
                       lab=tx.text(0, T[0], '', fontsize=13, fontweight='bold', color='#e0642a', ha='left', va='bottom', zorder=9))

    def tchart_update(self, h):
        c = self.tc; k0 = min(self.n - 3, np.floor(h / 3) * 3); t = float(np.interp(h, c['ks'], c['T']))
        c['cur'].set_x(k0) if hasattr(c['cur'], 'set_x') else None
        try: c['cur'].set_xy([[k0, 0], [k0, 1], [k0 + 3, 1], [k0 + 3, 0], [k0, 0]])
        except Exception: pass
        c['fr'].set_x(k0); c['dot'].set_data([h], [t]); c['lab'].set_position((h + self.n * 0.006, t)); c['lab'].set_text(f"{t:.0f} {({'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'})[self.L]}" if c.get('unit') == 'wind' else f"{t:+.0f}°".replace('+0°', '0°').replace('-0°', '0°'))

    def days_update(self, h):
        for a, b, bg, fill, t1, t2, x, w in self.dstrip:
            f = 0 if h <= a else 1 if h >= b else (h - a) / max(1e-6, b - a); cur = a <= h < b or (h >= self.n and b >= self.n)
            fill.set_width(w * f); fill.set_alpha(0.95 if cur else 0.35); bg.set_facecolor('#ffe2cc' if cur else '#eef1f5')
            t1.set_color('#14233a'); t2.set_color('#14233a' if cur else '#5b6b7e')

    def footer(self):
        F, X, Y = self.fig, self.X, self.lay; fx, fy, ha, fs, ml = Y['footer']
        a = f"{X['model']}: {SRC} · {X['run']} {self.run_txt}"; b = f"{X['upd']} {self.upd_txt} ({X['tz']})"; c = '@osmon_obhavo · @ObHavo_ECMWF_bot'
        F.text(fx, fy, f"{a}\n{b}\n{c}" if ml else f"{a} · {b}   {c}", fontsize=fs + (1 if ml else 0), color='#8091a4', ha=ha, va='top' if ml else 'center', linespacing=1.5)

    def sample_city(self, c, h, which):
        d = self.d; x = (c[4] - d.lon[0]) / RES; y = (d.lat[0] - c[5]) / RES
        if which == 'temp': a = d.temp(h)
        elif which == 'wind': u, v = d.wind(h); a = np.hypot(u, v)
        elif which == 'pressure': a = d.pres(h)
        else: a = d.prate(h) * 3.0
        return float(map_coordinates(a, [[y], [x]], order=1, mode='nearest')[0])

    def storms(self, hh):
        """the lightning bolts (21.12.2026, the standard of the Osmon maps): where ≥ 1 mm falls in 3 h, the air holds ≥ 400 J/kg (ECMWF MUCAPE) and it is warmer
        than +2 °C; the strongest place in every 4° square, at most 12"""
        for a_ in getattr(self, '_tb', []): a_.remove()
        self._tb = []; d = self.d; K = d.cape(hh)
        if K is None: return
        R = d.prate(hh) * 3.0; T = d.temp(hh); S = np.where((R >= 1.0) & (K >= 400) & (T > 2.0), K * np.minimum(R, 10), 0)
        if not S.any(): return
        from scipy.ndimage import maximum_filter
        w = max(3, int(round(4 / RES))); pk = (S == maximum_filter(S, size=w)) & (S > 0); ys, xs = np.nonzero(pk)
        o = np.argsort(-S[ys, xs])[:12]
        for y, x in zip(ys[o], xs[o]):
            self._tb.append(self.mapax.scatter([d.lon[x]], [d.lat[y] if not PROJ else fy(d.lat[y])], marker=BOLT, s=520, c='#ffc21a', edgecolors='#5c3d00', linewidths=1.4, zorder=8.5))

    def frame(self, h):  # h: hours after self.h0 (float)
        d = self.d; hh = self.h0 + h; ax = self.mapax; T = d.temp(hh)
        if self.which == 'precip': self.storms(hh)
        if self.which == 'pressure':
            Pf = gaussian_filter(d.pres(hh), 1.2); img = P_CMAP(np.clip((Pf - 980) / 70, 0, 1)).astype(np.float32); img[..., 3] = 0.62
            for c_ in getattr(self, '_pc', []): c_.remove()
            self._pc = []; L = np.arange(960, 1080, 4)
            cs = ax.contour(d.lon, d.lat, Pf, levels=L, colors='#1d2b44', linewidths=[1.6 if v % 20 == 0 else 0.8 for v in L], alpha=0.55, zorder=4)
            self._pc.append(cs)
            for a_ in getattr(self, '_pa', []): a_.remove()
            self._pa = []; HL = {'ru': ('Н', 'В'), 'uz': ('P', 'Y'), 'en': ('L', 'H')}[self.L]
            for tr in self.tracks:   # the paths so far and the centre now (the depth of the colour by how deep it is)
                P_ = [p for p in tr['pts'] if p[0] <= h + 1e-6]
                if not P_ or tr['pts'][0][0] > h or tr['end'] < h - 3: continue
                kind = P_[-1][1]; col = '#d23a3a' if kind == 'L' else '#2f62d9'
                xs = [p[3] for p in P_]; ys = [p[4] for p in P_]
                if len(P_) > 1: self._pa += ax.plot(xs, ys, '-', color=col, lw=2.6, alpha=0.75, zorder=6, solid_capstyle='round'); self._pa += ax.plot(xs[::4], ys[::4], 'o', color=col, ms=4, alpha=0.8, zorder=6)
                k = int(np.searchsorted([p[0] for p in tr['pts']], h)); k = min(k, len(tr['pts']) - 1); p1 = tr['pts'][k]; p0 = tr['pts'][max(0, k - 1)]
                w_ = 0 if p1[0] == p0[0] else (h - p0[0]) / (p1[0] - p0[0]); lo = p0[3] + (p1[3] - p0[3]) * w_; la = p0[4] + (p1[4] - p0[4]) * w_; pv = p0[2] + (p1[2] - p0[2]) * w_
                strong = pv <= 990 or pv >= 1040
                self._pa.append(ax.text(lo, la, HL[0] if kind == 'L' else HL[1], fontsize=24 if strong else 19, fontweight='bold', color='white', ha='center', va='center', zorder=8,
                                        bbox=dict(boxstyle='circle,pad=0.28', fc=col, ec='white', lw=2.4)))
                self._pa.append(ax.text(lo, la - 2.1, f"{pv:.0f}", fontsize=12, fontweight='bold', color='#14233a', ha='center', va='top', zorder=8, bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='none', alpha=0.9)))
        elif self.which == 'wind':
            u, v = d.wind(hh); S = gaussian_filter(np.hypot(u, v), 1.2); img = W_L[np.clip(np.digitize(S, W_LEV) - 1, 0, len(W_L) - 1)].copy(); img[..., 3] = 0.9   # classes, as in the legend
            self._flow(u, v, S)
        elif self.which == 'temp':
            if AREA == 'world': img = self.tcls[np.digitize(T, TE)].copy(); img[..., 3] = 0.92
            else:   # 4 °C classes everywhere (20.12.2026); the 0.25° grid upsampled ×4 first, so the class edges are smooth lines, not squares
                import cv2; Tu = cv2.resize(T.astype(np.float32), (T.shape[1] * 4, T.shape[0] * 4), interpolation=cv2.INTER_CUBIC)
                img = self.tcls[np.digitize(Tu, TE)].copy(); img[..., 3] = 0.90
        else:
            R = d.prate(hh) * 3.0; idx = np.digitize(R, P_LEV) - 1; snow = d.snowy(hh, T); img = np.zeros(R.shape + (4,), np.float32); ok = idx >= 0; ii = np.clip(idx, 0, len(RAIN_L) - 1)
            img[ok] = np.where(snow[ok][:, None], SNOW_L[ii[ok]], RAIN_L[ii[ok]])
            if d.C is not None:  # the cloud veil under the precipitation: 0 at 30 %, 0.55 at 100 %, smoothed (no grid squares)
                va = (np.clip((gaussian_filter(d.cloud(hh), 1.5) - 30) / 70, 0, 1) * 0.55).astype(np.float32); pa = img[..., 3]
                ao = pa + va * (1 - pa); vc = np.array(CLOUD_RGB, np.float32)
                img[..., :3] = np.where(ao[..., None] > 0, (img[..., :3] * pa[..., None] + vc * (va * (1 - pa))[..., None]) / np.maximum(ao, 1e-6)[..., None], 0); img[..., 3] = ao
        if PROJ: img = img[self.r0] * (1 - self.rw) + img[self.r1] * self.rw
        self.im.set_data(img)
        if STEP3: hh = round(hh / 3) * 3; h = hh - self.h0   # the label, the numbers and the cursor: the nearest 3-hour step
        w = self.which if self.which in ('temp', 'wind', 'pressure') else 'precip'; ms = {'ru': 'м/с', 'uz': 'm/s', 'en': 'm/s'}[self.L]
        mm_ = {'ru': 'мм', 'uz': 'mm', 'en': 'mm'}[self.L]
        fmt = lambda nm, v: (f"{nm} {v:.0f}" if w == 'pressure' else f"{nm} {v:+.0f}°".replace('+0°', '0°').replace('-0°', '0°') if w == 'temp' else f"{nm} {v:.0f} {ms}" if w == 'wind' else (f"{nm} {v:.1f}".replace('.', ',') + f" {mm_}" if v >= 0.1 else nm))   # 21.12.2026: no dash where it is dry — only the name
        for k, c in enumerate(CITIES):
            if k in self.lab: self.lab[k].set_text(fmt(c[1 + ['ru', 'uz', 'en'].index(self.L)], self.sample_city(c, hh, w)))
        for t, nm, r in self.rlab: t.set_text(fmt(nm, self.sample_city(('', '', '', '', r[3], r[4]), hh, w)))
        for tc_, r in getattr(self, 'tcirc', []):   # the temperature in the circle, coloured by its class
            t_ = self.sample_city(('', '', '', '', r[3], r[4]), hh, 'temp'); col = self.tcls[int(np.clip(np.searchsorted(TE, t_), 0, len(self.tcls) - 1))][:3]
            tc_.set_text(f"{t_:+.0f}°".replace('+0°', '0°').replace('-0°', '0°').replace('-', '−')); tc_.get_bbox_patch().set_facecolor(col)
            rgb = np.array(col); tc_.set_color('white' if (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) < 0.62 else '#14233a')
        if getattr(self, 'bd', None): self.board_update(hh)
        if getattr(self, 'ecl', None) is not None:  # the ECMWF chart line: base time · valid time · step
            v = self.hr_dt(hh); b = self.d.run; E = lambda x: f"{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][x.weekday()]} {x.day:02d} {MON['en'][x.month - 1]} {x.year} {x.hour:02d} UTC"
            self.ecl.set_text(f"Base time: {E(b)}   Valid time: {E(v)}   Step: +{hh:.0f} h   ·   © ECMWF Open Data, IFS HRES 0.25° (CC-BY-4.0)")
        l = self.local(hh); self.when.set_text(f"{WD[self.L][l.weekday()]}, {l.day} {MONF[self.L][l.month - 1]} · {l.hour:02d}:{l.minute:02d}" if self.L != 'uz' else f"{WD[self.L][l.weekday()]}, {l.day}-{MONF['uz'][l.month - 1]} · {l.hour:02d}:{l.minute:02d}")   # the weekday and the month in full (20.12.2026)
        self.when2.set_text(f"{self.X['tz']} · +{h:.0f} h")
        if getattr(self, 'dstrip', None): self.days_update(h)
        if getattr(self, 'tc', None): self.tchart_update(h)
        if self.lay.get('meteo'):
            self.cur.set_xdata([h, h]); [x.set_xdata([h, h]) for x in self.cur2]; self.tdot.set_data([h], [float(np.interp(h, *self.mT))])
        elif self.lay.get('chart'): self.cur.set_xdata([h, h])
        for k, c in enumerate([c for c in CITIES if c[6]] if (self.lay.get('chart') and not self.lay.get('meteo')) else []): self.dots[k].set_data([h], [self.sample_city(c, hh, self.which if self.which in ('precip', 'wind') else 'temp')])
        self.fig.canvas.draw(); return np.asarray(self.fig.canvas.buffer_rgba())[..., :3]


def add_sound(R, hs, f, which, fps):
    """The weather's sound (prob/sound.py, 21.12.2026, the owner: «добавь на видео звук дождя и снега и ветра»): the rain, the snow, the thunder and the
    wind of Tashkent as the film runs; the temperature film a calm pad with a little wind, the pressure film the wind"""
    try:
        sys.path.insert(0, str(ROOT / 'prob')); import sound
        c = ('', '', '', '', 69.28, 41.31); lv = []
        for h in hs:
            hh = R.h0 + h; mm = R.sample_city(c, hh, 'precip'); t = R.sample_city(c, hh, 'temp')
            w = R.sample_city(c, hh, 'wind') if R.d.U is not None else 2.0
            K = R.d.cape(hh); k = 0.0
            if K is not None: k = float(map_coordinates(K, [[(R.d.lat[0] - c[5]) / RES], [(c[4] - R.d.lon[0]) / RES]], order=1, mode='nearest')[0])
            lv.append({'rain': float(np.clip((mm - 0.05) / 2.5, 0, 1)), 'snow': t <= 0.5, 'wind': float(np.clip((w - 1) / 13, 0, 1)), 'storm': 1.0 if (k >= 400 and mm >= 1 and t > 2) else 0.0})
        mode = {'precip': 'radar', 'wind': 'wind', 'pressure': 'wind', 'temp': 'temp'}.get(which, 'radar')
        wav = str(f) + '.wav'; sound.track(lv, 1.0 / fps, wav, mode=mode); sound.mux(f, wav)
    except Exception as e: print('sound', repr(e), flush=True)


def encode(frames_iter, out, fps_in, size=(W_, H_)):
    out = pathlib.Path(out); tmp = out.with_name('.' + out.name + '.part.mp4'); T = VC.TELEGRAM_EXPORT_SETTINGS; Q = VC.VIDEO_BITRATE
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{size[0]}x{size[1]}', '-framerate', str(fps_in), '-i', '-', '-f', 'lavfi', '-i', T['silent_audio'], '-map', '0:v', '-map', '1:a',
           '-vf', f"framerate=fps={T['fps']}:interp_start=0:interp_end=255:scene=100,format={T['pix_fmt']}",   # 21.12.2026: the frames in between are blended, so the films run smooth '-c:v', VC.VIDEO_CODEC, '-crf', str(Q['crf']), '-maxrate', '3500k', '-bufsize', '7000k', '-preset', os.environ.get('RADAR_PRESET', 'veryfast'), '-tune', T['tune'],
           '-c:a', T['audio'], '-b:a', T['audio_bitrate'], '-shortest', '-movflags', T['movflags'], str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames_iter: p.stdin.write(fr.tobytes())
    p.stdin.close(); assert p.wait() == 0, 'ffmpeg failed'; tmp.replace(out); return out


def set_world():
    global EXT, RES, ASPECT, LOFF, AREA, CITIES, REGIONS
    global PROJ
    EXT = (-180.0, 180.0, -56.0, 78.0); RES = 0.25; ASPECT = 1.0; LOFF = 2.0; AREA = 'world'; PROJ = 'miller'; CITIES = WORLD_CITIES; REGIONS = []
    for L, w in (('ru', 'Весь мир'), ('uz', 'Butun dunyo'), ('en', 'Whole world')): TX[L]['area'] = w


EU_CITIES = [('lon', 'Лондон', 'London', 'London', -0.13, 51.51, 0), ('par', 'Париж', 'Parij', 'Paris', 2.35, 48.86, 0), ('ber', 'Берлин', 'Berlin', 'Berlin', 13.40, 52.52, 0),
    ('mad', 'Мадрид', 'Madrid', 'Madrid', -3.70, 40.42, 0), ('rom', 'Рим', 'Rim', 'Rome', 12.50, 41.90, 0), ('mow', 'Москва', 'Moskva', 'Moscow', 37.62, 55.75, 0),
    ('ist', 'Стамбул', 'Istanbul', 'Istanbul', 28.98, 41.01, 0), ('war', 'Варшава', 'Varshava', 'Warsaw', 21.01, 52.23, 0), ('sto', 'Стокгольм', 'Stokgolm', 'Stockholm', 18.07, 59.33, 0),
    ('kyi', 'Киев', 'Kiyev', 'Kyiv', 30.52, 50.45, 0), ('ath', 'Афины', 'Afina', 'Athens', 23.73, 37.98, 0), ('osl', 'Осло', 'Oslo', 'Oslo', 10.75, 59.91, 0),
    ('vie', 'Вена', 'Vena', 'Vienna', 16.37, 48.21, 0), ('dub', 'Дублин', 'Dublin', 'Dublin', -6.26, 53.35, 0), ('lis', 'Лиссабон', 'Lissabon', 'Lisbon', -9.14, 38.72, 0),
    ('hel', 'Хельсинки', 'Xelsinki', 'Helsinki', 24.94, 60.17, 0), ('buc', 'Бухарест', 'Buxarest', 'Bucharest', 26.10, 44.43, 0), ('ank', 'Анкара', 'Anqara', 'Ankara', 32.85, 39.93, 0),
    ('mil', 'Милан', 'Milan', 'Milan', 9.19, 45.46, 0), ('kaz', 'Казань', 'Qozon', 'Kazan', 49.11, 55.79, 0)]
AS_CITIES = [('tas', 'Ташкент', 'Toshkent', 'Tashkent', 69.28, 41.31, 0), ('pek', 'Пекин', 'Pekin', 'Beijing', 116.40, 39.90, 0), ('tyo', 'Токио', 'Tokio', 'Tokyo', 139.69, 35.69, 0),
    ('del', 'Дели', 'Dehli', 'Delhi', 77.21, 28.61, 0), ('dxb', 'Дубай', 'Dubay', 'Dubai', 55.27, 25.20, 0), ('bkk', 'Бангкок', 'Bangkok', 'Bangkok', 100.50, 13.76, 0),
    ('sel', 'Сеул', 'Seul', 'Seoul', 126.98, 37.57, 0), ('sha', 'Шанхай', 'Shanxay', 'Shanghai', 121.47, 31.23, 0), ('thr', 'Тегеран', 'Tehron', 'Tehran', 51.39, 35.69, 0),
    ('alm', 'Алматы', 'Olmaota', 'Almaty', 76.89, 43.24, 0), ('bom', 'Мумбаи', 'Mumbay', 'Mumbai', 72.88, 19.08, 0), ('nsk', 'Новосибирск', 'Novosibirsk', 'Novosibirsk', 82.92, 55.03, 0),
    ('hkg', 'Гонконг', 'Gonkong', 'Hong Kong', 114.17, 22.32, 0), ('kbl', 'Кабул', 'Kobul', 'Kabul', 69.21, 34.56, 0), ('ula', 'Улан-Батор', 'Ulan-Bator', 'Ulaanbaatar', 106.91, 47.92, 0),
    ('ruh', 'Эр-Рияд', 'Ar-Riyod', 'Riyadh', 46.68, 24.71, 0), ('kar', 'Карачи', 'Karochi', 'Karachi', 67.01, 24.86, 0), ('dac', 'Дакка', 'Dakka', 'Dhaka', 90.41, 23.81, 0),
    ('irk', 'Иркутск', 'Irkutsk', 'Irkutsk', 104.28, 52.29, 0), ('ast', 'Астана', 'Ostona', 'Astana', 71.45, 51.17, 0)]
AREAS7 = {'eurasia': ((-12.0, 150.0, 12.0, 76.0), None, ('Евразия', 'Yevrosiyo', 'Eurasia')), 'europe': ((-25.0, 65.5, 35.0, 66.0), EU_CITIES, ('Европа', 'Yevropa', 'Europe')), 'asia': ((35.0, 158.0, 5.0, 55.0), AS_CITIES, ('Азия', 'Osiyo', 'Asia'))}


def set_area(name):
    """Europe / Asia for the 7-day radar: the world's look (full-width map, the legend band, Miller), its own box and cities"""
    global EXT, CITIES, REGION
    set_world(); REGION = name
    if name in AREAS7:
        EXT, CITIES, nm = AREAS7[name]
        if CITIES is None: CITIES = [c for c in EU_CITIES if c[0] in ('lon', 'mos', 'ist', 'par', 'ber')] + AS_CITIES   # Eurasia: a few of Europe's and Asia's
        for L, w in zip(('ru', 'uz', 'en'), nm): TX[L]['area'] = w


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('npz', nargs='*'); ap.add_argument('--fixture', action='store_true'); ap.add_argument('--langs', default='ru,uz,en'); ap.add_argument('--which', default='precip,temp')
    ap.add_argument('--step3', action='store_true'); ap.add_argument('--mute', action='store_true'); ap.add_argument('--hours', type=int, default=72); ap.add_argument('--sub', type=int, default=3); ap.add_argument('--fps', type=float, default=12); ap.add_argument('--now'); ap.add_argument('--layout', default='land', choices=['land', 'port', 'portm', 'landm', 'mgh', 'mgv', 'vert', 'board']); ap.add_argument('--area', default='ca', choices=['ca', 'world', 'europe', 'asia', 'eurasia']); ap.add_argument('--clouds', action='store_true'); a = ap.parse_args()
    global CLOUDS, STEP3, EXT, CITIES
    CLOUDS = a.clouds; STEP3 = a.step3
    if a.layout in ('portm', 'port') and a.area in (None, '', 'ca'): EXT = (54.0, 77.0, 33.0, 48.5)
    if a.layout == 'land' and a.area in (None, '', 'ca') and a.hours > 40 and a.which != 'pressure': EXT = (41.5, 89.5, 34.8, 49.6)   # the map over Tashkent's chart: the frame filled
    if a.layout == 'board' and a.area in (None, '', 'ca'): EXT = (55.2, 74.6, 36.4, 46.4) if a.hours <= 40 else (53.3, 76.5, 36.6, 46.0)   # over the chart: a wider frame so the whole country fits   # Uzbekistan close
    if a.layout == 'vert' and a.area in (None, '', 'ca'): EXT = (54.0, 76.5, 28.6, 54.0) if a.hours <= 100 else (50.5, 80.0, 29.5, 53.5)   # 7/15 days: a lower map over Tashkent's chart   # the radar alone, vertical: a tall map
    if a.layout == 'landm' and a.area in (None, '', 'ca'): EXT = (40.0, 90.0, 35.0, 47.6)   # landscape: the wide strip of Central Asia   # portrait: Uzbekistan and its neighbours fill the square map
    if a.area == 'world': set_world()
    elif a.area in AREAS7:
        set_area(a.area)
        if a.area == 'eurasia' and a.layout == 'vert': EXT = (40.0, 96.0, 12.0, 74.0) if a.hours <= 80 else (36.0, 100.0, 18.0, 70.0)
        CITIES = [c for c in CITIES if EXT[0] + 1 < c[4] < EXT[1] - 1 and EXT[2] + 1 < c[5] < EXT[3] - 1]   # no labels hanging off the map   # vertical: the Siberian high's road to Central Asia
    if CLOUDS:
        for L, w in (('ru', 'Осадки и облака'), ('uz', 'Yog‘in va bulutlar'), ('en', 'Precipitation and clouds')): TX[L]['p'] = w
    if a.hours > 200:  # 15 days (19.12.2026 versions)
        for L, w in (('ru', '15 дней · шаг 3 часа'), ('uz', '15 kun · har 3 soat'), ('en', '15 days · every 3 h')): TX[L]['h72'] = w
    elif a.hours > 100:  # the 7-day radar: the title says so
        for L, w in (('ru', '7 дней · шаг 3 часа'), ('uz', '7 kun · har 3 soat'), ('en', '7 days · every 3 h')): TX[L]['h72'] = w
    elif a.step3:
        for L, w in (('ru', '72 часа · шаг 3 часа'), ('uz', '72 soat · har 3 soat'), ('en', '72 hours · every 3 h')): TX[L]['h72'] = w
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.fromisoformat(a.now).replace(tzinfo=dt.timezone.utc) if a.now else dt.datetime.now(dt.timezone.utc)
    if a.fixture: data = synth(now.replace(hour=0, minute=0, second=0, microsecond=0))
    else: data = load_real(a.npz[0], a.npz[1])
    maxh = min(max(data.tsteps), max(data.psteps))
    start = max(0, math.ceil((now - data.run).total_seconds() / 3600)); start = min(start, max(0, maxh - a.hours))      # from the next full hour; never beyond what the model has
    n = min(a.hours, maxh - start)
    run_txt = (data.run + dt.timedelta(hours=TZ)).strftime('%d.%m %H:%M'); upd_txt = (now + dt.timedelta(hours=TZ)).strftime('%H:%M %d.%m')
    meta = dict(layout=a.layout, width=LAY[a.layout]['size'][0], height=LAY[a.layout]['size'][1], run=data.run.strftime('%Y-%m-%dT%H:%M:%SZ'), built=now.strftime('%Y-%m-%dT%H:%M:%SZ'), start=(data.run + dt.timedelta(hours=start)).strftime('%Y-%m-%dT%H:%M:%SZ'), hours=n, tz='Asia/Tashkent', model=SRC, extent=EXT, synthetic=bool(a.fixture), files={})
    meta['analysis'] = analyse_world(data, start, n) if AREA == 'world' else analyse(data, start, n); meta['area'] = AREA
    if AREA in (None, '', 'ca'):
        try: meta['today'] = today_temps(data, start)
        except Exception as e: print('today failed', repr(e))
    if AREA == 'world' and not a.fixture:
        try:
            cy = cyclones(a.npz[1], start, n, data.run)
            if cy:
                for L in meta['analysis']: meta['analysis'][L]['c'] = cy[L]; meta['analysis'][L]['cs'] = cy['short'][L]
        except Exception as e: print('cyclones failed', repr(e))
    for L in a.langs.split(','):
        for which in a.which.split(','):
            if which == 'wind' and data.U is None: print('no wind fields: skipped'); continue
            R = Radar(data, which, L, start, n, run_txt=run_txt, upd_txt=upd_txt, layout=a.layout)
            def hmap(i):  # --step3: each 3-hour step stands still for 70 % of its time, then moves on smoothly to the next (19.12.2026, the owner)
                x = i / a.sub
                if not a.step3: return x
                k = math.floor(x / 3); f = (x - 3 * k) / 3; m = 0.0 if f < 0.35 else (lambda u: u * u * u * (u * (6 * u - 15) + 10))((f - 0.35) / 0.65)   # 21.12.2026 (the owner: «плавной анимацией»): a short stop, a long soft glide
                return min(float(n), 3 * k + 3 * m)
            HS = []
            def gen():
                last = None
                for i in range(n * a.sub + 1):
                    h = hmap(i); HS.append(h)
                    if last is None or h != last[0]: last = (h, R.frame(h).copy())
                    yield last[1]
                for _ in range(int(a.fps)): yield R.frame(n)          # a second on the last frame
            f = out / f'radar_{which}_{L}.mp4'; encode(gen(), f, a.fps, LAY[a.layout]['size'])
            if 'mapbox' not in meta:   # 22.12.2026: where the map sits in the frame and what it shows — tools/radar_tour.py zooms from one film into the next with it
                bb = R.mapax.get_window_extent(); Hf = R.fig.get_size_inches()[1] * R.fig.dpi
                meta['mapbox'] = [round(bb.x0, 1), round(Hf - bb.y1, 1), round(bb.x1, 1), round(Hf - bb.y0, 1)]; meta['xlim'] = list(map(float, R.mapax.get_xlim())); meta['ylim'] = list(map(float, R.mapax.get_ylim())); meta['proj'] = PROJ or ''
            plt.close(R.fig)
            if not a.mute: add_sound(R, HS + [n] * int(a.fps), f, which, a.fps)
            meta['files'][f'{which}_{L}'] = f.name; print('done', f.name, f.stat().st_size, flush=True)
    meta['duration'] = round((n * a.sub + 1 + int(a.fps)) / a.fps, 1); json.dump(meta, open(out / 'radar.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
