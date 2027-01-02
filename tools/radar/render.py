"""Osmon Weather Radar · the precipitation and cloud videos (the owner's brief, 23.12.2026).

  python3 tools/radar/render.py fields.npz OUTDIR [--layers precip,cloud] [--periods 72h,7d,14d] [--langs uz,ru] [--terr uz]
  → OUTDIR/<terr>/<layer>_<period>_<L>.mp4   1920×1080, 30 fps, H.264, and OUTDIR/<terr>/check/*.png (frames to look at)

Rules kept here:
  · stepped classes only: matplotlib contourf + ListedColormap + BoundaryNorm on FIXED levels; the legend is drawn from the SAME hex list;
    no per-frame normalisation, no transparency of the classes, no blur of class borders, no blending between frames (each model step is
    held, then cut to the next one); only the time marker moves smoothly.
  · real ECMWF steps only: 72 h → 3-hour totals, 7 and 14 days → 6-hour totals (tp(t) − tp(t − Δ) inside one run); cloud = total cloud cover
    at the step's time. Missing values stay missing (not drawn), never 0.
  · precipitation type from the model's ptype (WMO 4.201), drawn as hatching over the colour (the colour scale is not changed); not from 2 m
    temperature. Thunderstorms: the open-data IFS has no thunderstorm field, so none is drawn.
  · the map, its layers and the legend never move; geography is drawn once per video set and reused.
"""
import argparse, datetime as dt, math, os, pathlib, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools' / 'osmon'), str(ROOT / 'tools' / 'geo')]
W, H, FPS = 1920, 1080, 30

# ── the classes: ONE source of colours for the map and the legend ────────────────────────────────────────────────────────────────────
# the ECMWF standard (the owner, 29.12.2026): the classes and colours of ECMWF's «Rain and mean sea level pressure» charts — Magics style
# sh_blured_f05t300lst, levels 0.5 / 2 / 4 / 10 / 25 / 50 / 100 / 250 mm, colours cyan, greenish blue, blue, bluish purple, magenta, orange,
# red and charcoal above 250 mm; the snow and wet-snow rows keep their own hues on the same classes
HEX = ['#00FFFF', '#1E9BD7', '#0033FF', '#7A2BE2', '#E000E0', '#FF9900', '#FF0000', '#404040']    # rain: ECMWF colours
SHEX = ['#E6D4F7', '#CFB0EE', '#B596E3', '#9469CF', '#7442B0', '#55248F', '#3F1673', '#2A0A52']   # snow: lilac → violet (the same classes)
MHEX = ['#F8D2E6', '#F2B4D3', '#EE9FC6', '#E277AE', '#CF4F93', '#B23379', '#8E2161', '#68124A']   # wet snow / rain and snow: its own row
LEV = {3: [0.5, 2, 4, 10, 25, 50, 100, 250], 6: [0.5, 2, 4, 10, 25, 50, 100, 250]}   # ECMWF's levels, lower bounds (included); the last class open
def _tpal():
    """the Osmon temperature palette (the owner's brief, 24.12.2026): 2 °C classes inside ten fixed ranges — dark purple −40…−30, purple −30…−20,
    blue −20…−10, light blue −10…0, light yellow 0…10, yellow 10…20, orange 20…30, red 30…40, burgundy 40…50, dark burgundy above 50.
    The same value always gets the same colour; only the shown part of the legend adapts to the map."""
    R = [(-60, '#06010D', '#10031F'), (-50, '#14042A', '#1E0736'), (-40, '#24093F', '#3F1870'), (-30, '#4E2185', '#7350B0'), (-20, '#2A47B0', '#3D7ED0'), (-10, '#4E9FDE', '#BFE4F2'),
         (0, '#FFF7CF', '#FCE79C'), (10, '#FADB6E', '#F4BF3D'), (20, '#F2A33B', '#EB772B'), (30, '#E0522C', '#C42B2C'),
         (40, '#A31F36', '#7D1630')]
    def mix(a, b, q): return '#%02X%02X%02X' % tuple(round(int(a[i:i + 2], 16) * (1 - q) + int(b[i:i + 2], 16) * q) for i in (1, 3, 5))
    cols = ['#030008']
    for lo, ca, cb in R:
        for i in range(5): cols.append(mix(ca, cb, i / 4))
    cols.append('#4E0C20')
    lev = [-100] + list(range(-60, 52, 2)) + [TOP]   # −60…+50 °C in 2 °C classes, open ends below and above
    return lev, cols
CHEX = ['#F7FAFC', '#ECF1F6', '#E0E7EF', '#D3DDE7', '#C6D2DE', '#B8C6D4', '#AABACA', '#9CAEC0', '#8FA3B6', '#8398AD']   # 0–10 … 90–100 %
CLEV = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
# 10 m wind speed (the owner, 29.12.2026: a wind film for every territory, the bot's «Shamol» button): m/s classes, calm pale → storm dark red
# OSMON Wind Engine 7.0 (the owner, 29.12.2026): the fixed stepped OSMON scale (not an ECMWF / Uzhydromet warning scale), one legend per film
WLEV = [0, 2, 4, 6, 8, 10, 12, 15, 20, 25, 30, 40]
WHEX = ['#E8EDF2', '#B8DFF4', '#64C8CB', '#49B675', '#9DCE47', '#F5DE48', '#F5A623', '#EF6337', '#D73038', '#C62828', '#8E24AA', '#4A148C']
# the upper levels: their own fixed scale (jet streams reach 60–100 m/s)
ULEV = [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 85]
UHEX = ['#EEF2F6', '#CFE6F3', '#9FD2E6', '#64C8CB', '#49B675', '#9DCE47', '#F5DE48', '#F5A623', '#EF6337', '#D73038', '#8E24AA', '#4A148C']
WLEVEL = None   # None: the 10 m wind; 850 / 500 / 250 …: that pressure level (hPa)
def wpal(): return (ULEV, UHEX) if WLEVEL else (WLEV, WHEX)
# visibility (fog film, km): < 0.2, 0.2–0.5, 0.5–1, 1–2, 2–5, 5–10; 10 km and more stays clear (no fill)
VLEV = [0, 0.05, 0.2, 0.5, 1, 5, 10]                                                   # km: the Osmon visibility palette (the owner, 24.12.2026)
VHEX = ['#5A0F1E', '#D7263D', '#F28C28', '#F6D44A', '#9FB4C8', '#DADDE1']              # <50 m, 50–200 m, 200–500 m, 500–1000 m, 1–5 km, 5–10 km; >10 km no fill
VLAB = ['0', '50 m', '200 m', '500 m', '1 km', '5 km', '10 km']
def vclass(v, L):
    """the visibility CLASS of a value (km) — the film shows a calculated estimate, so the centres get the class, never a metre figure"""
    lab = {'uz': ['<50 m', '50–200 m', '200–500 m', '0,5–1 km', '1–5 km', '5–10 km', '>10 km'], 'ru': ['<50 м', '50–200 м', '200–500 м', '0,5–1 км', '1–5 км', '5–10 км', '>10 км']}[L]
    return lab[min(6, int(np.searchsorted(VLEV, v, side='right') - 1))] if v < 10 else lab[6]                                          # 10 % classes; 90–100 % the last
TOP = 1e6                                                                              # the upper edge of the open last class
LAND, SEA, BORDER = '#F8FAFC', '#DDEAF3', '#698091'
TLEV, THEX = None, None
TRANGE = (-20, 20)
TERR, ZOOM, CLASS_LINES, INSET = 'uz', 2, True, None
TEMP_RANGE = (-40, 40)                                                                 # the legend's shown part (world / Europe / Asia: −60…+50)                         # the territory (tools/world/terr.py swaps it in)
PTYPE = {'frz': (3, 12)}                                                               # freezing rain from ptype; snow / rain from sf / tp
HATCH = {'snow': '..', 'mix': '//', 'frz': 'xx', 'tstm': '+'}
CH_TEND = {}   # where the chart's title ends, per language (drawn once)
TX0, TX1, CH_Y0, CH_Y1 = 118, W - 56, 932, 1012
TL_Y = 960                                                                              # the world films' time line (no chart)
HDR_H, FOOT_Y = 118, 810                                                               # header card bottom, footer card top
TLEV, THEX = _tpal()
PER = {'1d': dict(dt=3, n=7, hold=float(os.environ.get('OSMON_HOLD', '3.0'))), '48h': dict(dt=3, n=16, hold=23.0 / 15), '72h': dict(dt=3, n=24, hold=1.0), '7d': dict(dt=3, n=56, hold=29.7 / 55), '14d': dict(dt=3, n=112, hold=44.0 / 111)}   # every film in 3-hour steps (the owner, 24.12.2026)
INTERP = set()                                                                         # the 3-hour steps made between ECMWF's 6-hour steps (after 144 h)

WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
      'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
T = {'uz': dict(terr={'uz': 'O‘zbekiston'}, precip='Yog‘in', cloud='Umumiy bulutlilik', wind='Yer sathidagi shamol', ww='yer sathidagi shamol (10 m), m/s', uwind='Yuqori qatlam shamoli', uww=lambda l: f'{l} gPa sathidagi shamol, m/s', chart_uw=lambda l: f'Toshkent: {l} gPa sathida shamol, m/s', windL='Shamol', ipw='oraliq soat — model qadamlari orasida interpolyatsiya', gustL='zarba', wnote='chiziqlar — shamol yo‘nalishi va tezligi (model U/V)', chart_w='Toshkent: o‘rtacha shamol va zarbalar, m/s', ms='m/s', per={'1d': 'Ertangi kun prognozi', '48h': '48 soatlik prognoz', '72h': '72 soatlik prognoz', '7d': '7 kunlik prognoz', '14d': '14 kunlik prognoz'},
                radar='Modelning radarga o‘xshash animatsiyasi — haqiqiy radar kuzatuvi emas', model='Model prognozi',
                unit_p=lambda h: f'mm / {h} soat', unit_c='%', tot=lambda h: f'{h} soatlik yog‘in miqdori', cc='bulutlilik, %',
                kinds={'mix': 'qor aralash yomg‘ir', 'frz': 'muzli yomg‘ir', 'tstm': 'momaqaldiroq'}, rainL='Yomg‘ir', snowL='Qor', mixL='Ho‘l qor', cloudL='Bulut', vals='Raqamlar — markazlardagi model qiymatlari', mm='mm', acc=lambda a, b, h: f'{a}–{b} oralig‘idagi {h} soatlik yog‘in', inst='model holati', temp='Havo harorati', tt='2 m balandlikda havo harorati, °C', chart_t='Toshkent: havo harorati, °C',
                tstmL='momaqaldiroq (konvektiv yog‘in, model bahosi)',
                cloudNote='kulrang — bulutlilik (30/50/70/90 %), shu muddat', snowNote='Qor va yomg‘ir ulushi — modelning qor yog‘ishi (sf) bo‘yicha', chart_p='Toshkent: yog‘in, mm (ko‘k — yomg‘ir, pushti — ho‘l qor, binafsha — qor)', chart_c='Toshkent: bulutlilik, %',
                unc='Noaniqlik yuqoriroq', unc_note='Birinchi haftadan keyin noaniqlik oshadi',
                src=lambda res, run: f"Manba: ECMWF IFS {res} · hisob {run.day}-{MON['uz'][run.month - 1]} {run:%H} UTC",
                note='Sonli model prognozi', at='holat', fog='Tuman va ko‘rinish', vv='ko‘rinishning diagnostik bahosi (T, Td, shamol bo‘yicha; kuzatuv emas)', fogL='Ko‘rinish', km='km', clear='>10 km — bo‘yalmaydi', chart_f='O‘zbekiston: ko‘rinish pasaygan hudud ulushi, %', vals_f='Markazlarda — ko‘rinish toifasi (baho)', ip='modelda bu 3 soatlik muddat yo‘q (6 soatlik qadam) — oldingi muddat holati'),
     'ru': dict(terr={'uz': 'Узбекистан'}, precip='Осадки', cloud='Общая облачность', wind='Приземный ветер', ww='приземный ветер (10 м), м/с', uwind='Ветер на высоте', uww=lambda l: f'ветер на уровне {l} гПа, м/с', chart_uw=lambda l: f'Ташкент: ветер на {l} гПа, м/с', windL='Ветер', ipw='промежуточный час — интерполяция между шагами модели', gustL='порывы', wnote='линии — направление и скорость ветра (U/V модели)', chart_w='Ташкент: средний ветер и порывы, м/с', ms='м/с', per={'1d': 'Прогноз на завтра', '48h': 'Прогноз на 48 часов', '72h': 'Прогноз на 72 часа', '7d': 'Прогноз на 7 дней', '14d': 'Прогноз на 14 дней'},
                radar='Модельная радароподобная анимация — не наблюдения реального радара', model='Модельный прогноз',
                unit_p=lambda h: f'мм / {h} ч', unit_c='%', tot=lambda h: f'количество осадков за {h} ч', cc='облачность, %',
                kinds={'mix': 'снег с дождём', 'frz': 'ледяной дождь', 'tstm': 'гроза'}, rainL='Дождь', snowL='Снег', mixL='Мокрый снег', cloudL='Облака', vals='Цифры — модельные значения в центрах', mm='мм', acc=lambda a, b, h: f'осадки за {h} ч, {a}–{b}', inst='состояние модели', temp='Температура воздуха', tt='температура воздуха на высоте 2 м, °C', chart_t='Ташкент: температура воздуха, °C',
                tstmL='гроза (конвективные осадки, оценка модели)',
                cloudNote='серым — облачность (30/50/70/90 %), тот же срок', snowNote='Доля снега и дождя — по снегопаду модели (sf)', chart_p='Ташкент: осадки, мм (синий — дождь, розовый — мокрый снег, фиолетовый — снег)', chart_c='Ташкент: облачность, %',
                unc='Повышенная неопределённость', unc_note='После первой недели неопределённость прогноза повышается',
                src=lambda res, run: f"Источник: ECMWF IFS {res} · прогон {run.day} {MON['ru'][run.month - 1]} {run:%H} UTC",
                note='Численный модельный прогноз', at='на', fog='Туман и видимость', vv='диагностическая оценка видимости (по T, Td, ветру; не наблюдения)', fogL='Видимость', km='км', clear='>10 км — без заливки', chart_f='Узбекистан: доля территории с пониженной видимостью, %', vals_f='В центрах — класс видимости (оценка)', ip='в модели нет этого 3-часового срока (шаг 6 ч) — показан предыдущий срок')}


ENSL = {'uz': dict(t='Ansambl ({n} a’zo): 10–90 % oralig‘i va o‘rtacha', p='Yog‘in ehtimoli ({n} a’zo), %',
                  cap_t='ECMWF ansambli ({n} ta prognoz): {d}-kuni Toshkentda harorat {lo}…{hi} (80 % ehtimol).',
                  cap_p='{n} ta prognozdan {k} tasida 14 kun ichida Toshkentda 1 mm dan ortiq yog‘in bor ({pc} %).'),
        'ru': dict(t='Ансамбль ({n} членов): 10–90 % и среднее', p='Вероятность осадков ({n} членов), %',
                  cap_t='Ансамбль ECMWF ({n} прогнозов): на {d}-й день в Ташкенте {lo}…{hi} (вероятность 80 %).',
                  cap_p='В {k} из {n} прогнозов за 14 дней в Ташкенте выпадет больше 1 мм ({pc} %).')}


def ens_series(E, run, kind, frames):
    """the ensemble at the chart's times: temperature (Tashkent, °C) — 10 %, 90 %, mean; precipitation — % of members with ≥ 0.2 mm in the step"""
    if E is None or str(E['run']) != f'{run:%Y-%m-%dT%H:%MZ}' or int(E['members']) < 40: return None
    st = np.concatenate([[0], E['steps']]).astype(float)
    if kind == 'temp':
        T = E['t2'][:, :, 0]; ok = np.isfinite(T).all(1); T = T[ok]
        T = np.concatenate([T[:, :1], T], 1)                       # step 0: the first 6-hour value held (the chart starts at its first frame)
        h = np.array([(b - run).total_seconds() / 3600 for _, b in frames])
        V = np.stack([np.interp(h, st, m) for m in T])
        return dict(n=int(ok.sum()), p10=np.percentile(V, 10, 0), p90=np.percentile(V, 90, 0), mean=V.mean(0))
    if kind == 'precip':
        R = E['tp'][:, :, 0]; ok = np.isfinite(R).all(1); R = np.concatenate([np.zeros((int(ok.sum()), 1)), R[ok]], 1)
        a_ = np.array([(a - run).total_seconds() / 3600 for a, _ in frames]); b_ = np.array([(b - run).total_seconds() / 3600 for _, b in frames])
        A = np.stack([np.interp(b_, st, m) - np.interp(a_, st, m) for m in R])
        tot = np.array([m[-1] for m in R])
        return dict(n=int(ok.sum()), prob=100.0 * (A >= 0.2).mean(0), wet=int((tot > 1.0).sum()), tot=tot)
    return None


def num(x): s = f'{x:g}'.replace('.', ','); return s


def dname(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"


# ── the map frame: Lambert conformal, Uzbekistan in the middle band between the header and the footer ────────────────────────────────
class Map:
    def __init__(self):
        from pyproj import Transformer
        self.tr = Transformer.from_crs('EPSG:4326', '+proj=lcc +lat_1=37 +lat_2=45 +lat_0=41 +lon_0=64 +datum=WGS84 +units=m', always_xy=True)
        import json
        st = np.concatenate([np.asarray(l) for l in json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))['lines']['state']])
        xs, ys = self.p(st[:, 0], st[:, 1])                                       # the whole state border fits the band
        top, bot = HDR_H + 18, FOOT_Y - 52                                       # the band left between the panels: no territory under a panel, a strip of Afghanistan
        self.s = max((ys.max() - ys.min()) / (bot - top), (xs.max() - xs.min()) / (W - 200))
        cx = (xs.max() + xs.min()) / 2; self.X0 = cx - W / 2 * self.s; self.Y1 = ys.max() + top * self.s
        self.ext = (self.X0, self.X0 + W * self.s, self.Y1 - H * self.s, self.Y1)

    def p(self, lon, lat): return self.tr.transform(lon, lat)

    def px(self, lon, lat):
        x, y = self.p(lon, lat); return (np.asarray(x) - self.X0) / self.s, (self.Y1 - np.asarray(y)) / self.s


def fig_ax(M, transparent):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    f = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = f.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ax.set_xlim(M.ext[0], M.ext[1]); ax.set_ylim(M.ext[2], M.ext[3])
    if transparent: f.patch.set_alpha(0); ax.patch.set_alpha(0)
    return f, ax


def grab(f):
    import matplotlib.pyplot as plt
    f.canvas.draw(); a = np.asarray(f.canvas.buffer_rgba()).copy(); plt.close(f); return a


def base_layer(M):
    """the land, the seas and big lakes (from the cached layers), drawn once"""
    import json
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MP
    f, ax = fig_ax(M, False); f.patch.set_facecolor(LAND); ax.patch.set_facecolor(LAND)
    for g in json.load(open(HERE / 'layers_uz.json'))['water']:
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in polys:
            verts, codes = [], []
            for ring in poly:
                r = np.asarray(ring); x, y = M.p(r[:, 0], r[:, 1]); verts += list(zip(x, y)); codes += [MP.MOVETO] + [MP.LINETO] * (len(r) - 2) + [MP.CLOSEPOLY]
            ax.add_patch(PathPatch(MP(verts, codes), facecolor=SEA, edgecolor='#C6D8E6', lw=0.6, zorder=1))
    return grab(f)[..., :3]


# the 14 administrative centres (car-plate order), always shown: red dots with a white ring (the owner, 24.12.2026)
CENTRES = [('tc', 69.2401, 41.2995, 'Toshkent', 'Ташкент'), ('to', 69.3500, 41.0450, 'Nurafshon', 'Нурафшан'), ('si', 68.7842, 40.4897, 'Guliston', 'Гулистан'),
           ('ji', 67.8422, 40.1158, 'Jizzax', 'Джизак'), ('sa', 66.9597, 39.6542, 'Samarqand', 'Самарканд'), ('fe', 71.7864, 40.3864, 'Farg‘ona', 'Фергана'),
           ('na', 71.6726, 40.9983, 'Namangan', 'Наманган'), ('an', 72.3442, 40.7821, 'Andijon', 'Андижан'), ('qa', 65.7900, 38.8606, 'Qarshi', 'Карши'),
           ('su', 67.2783, 37.2242, 'Termiz', 'Термез'), ('bu', 64.4231, 39.7747, 'Buxoro', 'Бухара'), ('nv', 65.3792, 40.1039, 'Navoiy', 'Навои'),
           ('xo', 60.6333, 41.5500, 'Urganch', 'Ургенч'), ('qq', 59.6103, 42.4531, 'Nukus', 'Нукус')]
NEIGHBOURS = [((65.6, 45.55), 'QOZOG‘ISTON', 'КАЗАХСТАН'), ((74.6, 42.05), 'QIRG‘IZISTON', 'КЫРГЫЗСТАН'), ((71.4, 38.55), 'TOJIKISTON', 'ТАДЖИКИСТАН'),
              ((65.55, 37.02), 'AFG‘ONISTON', 'АФГАНИСТАН'), ((59.8, 39.3), 'TURKMANISTON', 'ТУРКМЕНИСТАН')]
GOLD = '#E8B84B'


def overlay_layer(M, L, want_values=False):
    """the relief shading, the borders (one Osmon set, Uzbekistan in gold), the 14 centres as red dots with large labels placed without
    overlaps, a few neighbouring cities, the neighbours' names — drawn once per language; never moves between frames.
    Returns the RGBA layer and, for the temperature films, where each centre's value tag goes (px)."""
    import json
    import matplotlib.patheffects as pe
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    f, ax = fig_ax(M, True); B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
    def lines(seq, **kw):
        for l in seq:
            a = np.asarray(l); x, y = M.p(a[:, 0], a[:, 1]); ax.plot(x, y, solid_capstyle='round', solid_joinstyle='round', **kw)
    lines(B['lines']['neighbours'], color='white', lw=2.4, alpha=0.7, zorder=3); lines(B['lines']['neighbours'], color='#1B2A3A', lw=1.0, zorder=3.05)
    lines(B['lines']['adm1'], color='white', lw=2.0, alpha=0.7, zorder=3.1); lines(B['lines']['adm1'], color='#2B3B4D', lw=0.85, zorder=3.15)
    lines(B['lines']['state'], color='#0B1A2C', lw=4.4, zorder=3.2); lines(B['lines']['state'], color=GOLD, lw=3.0, zorder=3.3)   # gold, a thin dark edge
    halo = [pe.withStroke(linewidth=4, foreground='white')]
    li = 0 if L == 'uz' else 1
    for (lo, la), uz, ru in NEIGHBOURS:   # the neighbours' names: large, quiet
        x, y = M.p(lo, la); ax.text(x, y, uz if li == 0 else ru, fontsize=17, fontweight='bold', color='#3A4E62', alpha=0.85, ha='center', va='center',
                                     family='Inter', path_effects=[pe.withStroke(linewidth=4, foreground='white', alpha=0.8)], zorder=4)
    foreign = [(c[L], c['lon'], c['lat']) for c in json.load(open(HERE / 'layers_uz.json'))['cities'] if c['cap']]
    pts = [(nm[li + 3], nm[1], nm[2], True, nm[0]) for nm in CENTRES] + [(n_, lo, la, False, None) for n_, lo, la in foreign]
    P = []
    for nm, lo, la, mine, key in pts:
        x, y = M.p(lo, la); px, py = float((x - M.X0) / M.s), float((M.Y1 - y) / M.s)
        if 20 < px < W - 20 and HDR_H + 8 < py < FOOT_Y - 8: P.append((nm, x, y, px, py, mine, key))
    boxes = [(px - 7, py - 7, px + 7, py + 7) for _, _, _, px, py, _, _ in P]
    for (lo, la), uz, ru in NEIGHBOURS:
        nn = uz if li == 0 else ru; x, y = M.p(lo, la); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
        w = TextPath((0, 0), nn, prop=FontProperties(family='Inter', weight='bold', size=17)).get_extents().width * 100 / 72 / 2 + 4; boxes.append((px - w, py - 15, px + w, py + 15))
    def over(b): return sum(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1])) for o in boxes) + \
        (1e5 if b[1] < HDR_H + 6 or b[3] > FOOT_Y - 6 or b[0] < 8 or b[2] > W - 8 else 0)
    def hit(b): return any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes) or b[1] < HDR_H + 6 or b[3] > FOOT_Y - 6 or b[0] < 8 or b[2] > W - 8
    vpos = {}
    order = sorted(P, key=lambda t: (not t[5], -sum(1 for o in P if abs(o[3] - t[3]) + abs(o[4] - t[4]) < 120)))
    for nm, x, y, px, py, mine, key in order:
        fs = 17.5 if mine else 13.5; fp = FontProperties(family='Inter', weight='bold' if mine else 'semibold', size=fs)
        tw_ = TextPath((0, 0), nm, prop=fp).get_extents().width * 100 / 72; th_ = fs * 100 / 72 * 0.78
        vw = 62 if (mine and want_values) else 0                 # room for the value tag right of the name (temperature films)
        if mine: ax.plot(x, y, 'o', ms=8.5, mfc='#D7263D', mec='white', mew=2.0, zorder=6)
        else: ax.plot(x, y, 'o', ms=5, mfc='#5A6B7C', mec='white', mew=1.2, zorder=5)
        best = None; cands = []
        for k_ in (1.0, 1.7, 2.5):
            for dx, dy, ha in [(11, 0, 'left'), (-11, 0, 'right'), (0, -17, 'center'), (0, 17, 'center'), (9, -15, 'left'), (9, 15, 'left'), (-9, -15, 'right'), (-9, 15, 'right'),
                               (14, -24, 'left'), (14, 24, 'left'), (-14, -24, 'right'), (-14, 24, 'right')]:
                if k_ > 1 and dy == 0: continue
                dx, dy = dx * k_, dy * k_; w_ = tw_ + vw; x0 = px + dx - (w_ if ha == 'right' else w_ / 2 if ha == 'center' else 0); yc = py + dy
                b = (x0 - 2, yc - th_ / 2 - 3, x0 + w_ + 3, yc + th_ / 2 + 3); cands.append((over(b), (dx, dy, ha, x0, yc, b)))
                if not hit(b): best = cands[-1][1]; break
            if best: break
        if best is None:
            if not mine: continue
            best = min(cands, key=lambda c: c[0])[1]   # a centre is always named: where it covers least
        dx, dy, ha, x0, yc, b = best; boxes.append(b)
        if mine and abs(dx) + abs(dy) > 30:   # a label moved away from its dot: a thin leader line, so it is never read as another city's
            ex = min(max(px, b[0]), b[2]); ey = min(max(py, b[1]), b[3]); d_ = max(1e-6, math.hypot(ex - px, ey - py))
            sx, sy = px + (ex - px) * 6 / d_, py + (ey - py) * 6 / d_
            ax.plot([M.X0 + sx * M.s, M.X0 + ex * M.s], [M.Y1 - sy * M.s, M.Y1 - ey * M.s], color='#0F2238', lw=1.3, zorder=5.5,
                    path_effects=[pe.withStroke(linewidth=3, foreground='white')])
        tx_ = M.X0 + x0 * M.s; ty_ = M.Y1 - yc * M.s
        ax.text(tx_, ty_, nm, fontproperties=fp, color='#0F2238' if mine else '#3A4E62', path_effects=halo, zorder=7, ha='left', va='center')
        if mine and want_values: vpos[key] = (int(x0 + tw_ + 8), int(yc))
    return (grab(f), vpos) if want_values else grab(f)


def relief_layer(M):
    """gentle hillshade, hills and mountains only (the plains stay flat colour), on the video's pixel grid; drawn once"""
    import importlib.util as iu
    from matplotlib.colors import LightSource
    from scipy.ndimage import map_coordinates
    sp = iu.spec_from_file_location('tempmap_make', ROOT / 'tools' / 'tempmap' / 'make.py'); TM = iu.module_from_spec(sp); sp.loader.exec_module(TM)
    lon, lat, Z = TM.dem()
    hs = LightSource(azdeg=315, altdeg=45).hillshade(Z, vert_exag=0.02, dx=1, dy=1)
    gx, gy = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    lo, la = M.tr.transform(M.X0 + gx.ravel() * M.s, M.Y1 - gy.ravel() * M.s, direction='INVERSE')
    ii = (np.asarray(la) - lat[0]) / (lat[1] - lat[0]); jj = (np.asarray(lo) - lon[0]) / (lon[1] - lon[0])
    h_ = map_coordinates(hs, [ii, jj], order=1, cval=0.71).reshape(H, W); z_ = map_coordinates(Z, [ii, jj], order=1, cval=0).reshape(H, W)
    mt = np.clip((z_ - 600) / 900, 0, 1); sh = np.clip((0.71 - h_) * 0.45, 0, 0.16) * mt; hl = np.clip((h_ - 0.71) * 0.35, 0, 0.09) * mt
    a = np.maximum(sh, hl); rgb = np.where((hl > sh)[..., None], 255, 0)
    return np.dstack([rgb * np.ones(3), a * 255]).astype(np.uint8)     # straight (not premultiplied) RGBA


def field_layer(M, lon, lat, v, kind, h, types=None, snow=None, cloud=None):
    """one model step: the stepped classes (+ the type hatching), transparent elsewhere"""
    import matplotlib as mpl
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from scipy.ndimage import zoom
    f, ax = fig_ax(M, True)
    LO, LA = np.meshgrid(lon, lat); X, Y = M.p(LO, LA)
    # a 2× cubic refinement of the grid gives natural zone outlines on a 1920 px map (no pixel steps, no circles); values are not invented
    # between steps in time, and the classes stay hard-edged
    fin = np.isfinite(v); vv = np.where(fin, v, 0)
    Z = zoom(vv, ZOOM, order=3); Fm = zoom(fin.astype(np.float32), ZOOM, order=1) > 0.5
    Xz, Yz = zoom(X, ZOOM, order=1), zoom(Y, ZOOM, order=1); Z = np.where(Fm, Z if kind == 'temp' else np.clip(Z, 0, None), np.nan)
    if kind == 'precip' and cloud is not None:   # the cloud of the same step under the precipitation: a light translucent grey (30 / 50 / 70 / 90 %)
        Cz = np.where(Fm, zoom(np.nan_to_num(cloud), ZOOM, order=1), np.nan)
        ax.contourf(Xz, Yz, Cz, levels=[30, 50, 70, 90, 101], colors=['#9AA7B4', '#8794A3', '#748293', '#627084'], alpha=0.28, antialiased=True, zorder=1.6)
    if kind == 'precip':
        lev = LEV[h] + [TOP]
        r = np.clip(zoom(np.nan_to_num(snow), ZOOM, order=1), 0, 1) if snow is not None else np.zeros_like(Z)   # the snow share, 0…1
        # by the snow share of the model's own snowfall: rain < 30 %, wet snow 30–70 %, snow ≥ 70 % (never from 2 m temperature)
        for part, hx in ((np.where(r < 0.3, Z, np.nan), HEX), (np.where((r >= 0.3) & (r < 0.7), Z, np.nan), MHEX), (np.where(r >= 0.7, Z, np.nan), SHEX)):
            cm = ListedColormap(hx); nm = BoundaryNorm(lev, cm.N)
            ax.contourf(Xz, Yz, part, levels=lev, cmap=cm, norm=nm, antialiased=True, zorder=2)
            if CLASS_LINES: ax.contour(Xz, Yz, part, levels=lev[:-1], colors='#22374B', linewidths=0.4, alpha=0.4, zorder=2.2)
    elif kind == 'temp':
        cm = ListedColormap(THEX); nm = BoundaryNorm(TLEV, cm.N)
        ax.contourf(Xz, Yz, Z, levels=TLEV, cmap=cm, norm=nm, antialiased=True, zorder=2)
        if CLASS_LINES: ax.contour(Xz, Yz, Z, levels=[x for x in TLEV[1:-1] if x != 0], colors='#22374B', linewidths=0.35, alpha=0.45, zorder=2.2)
        ax.contour(Xz, Yz, Z, levels=[0], colors='#14233A', linewidths=1.3, linestyles='--', zorder=2.3)   # 0 °C
    elif kind == 'wind':
        lv_, hx_ = wpal(); cm = ListedColormap(hx_); nm = BoundaryNorm(lv_ + [TOP], cm.N)
        ax.contourf(Xz, Yz, np.clip(Z, 0, 150), levels=lv_ + [TOP], cmap=cm, norm=nm, antialiased=True, zorder=2)   # filled contours, hard class edges
        ax.contour(Xz, Yz, Z, levels=lv_[1:], colors='#22374B', linewidths=0.35, alpha=0.40, zorder=2.2)
    elif kind == 'fog':   # visibility classes; 10 km and more transparent
        Zc = np.where(np.isfinite(Z), np.clip(Z, 0, 20), np.nan); Zc = np.where(Zc >= 10, np.nan, Zc)
        cm = ListedColormap(VHEX); nm = BoundaryNorm(VLEV, cm.N)
        ax.contourf(Xz, Yz, Zc, levels=VLEV, cmap=cm, norm=nm, antialiased=True, zorder=2)
        ax.contour(Xz, Yz, Z, levels=[1], colors='#3B1A10', linewidths=0.8, alpha=0.6, zorder=2.2)   # 1 km: fog
    else:
        lev, hx = CLEV + [TOP], CHEX
        cm = ListedColormap(hx); nm = BoundaryNorm(lev, cm.N)
        ax.contourf(Xz, Yz, np.clip(Z, 0, 100), levels=lev, cmap=cm, norm=nm, antialiased=True, zorder=2)
        ax.contour(Xz, Yz, Z, levels=[30, 70], colors='#3A5068', linewidths=0.5, alpha=0.45, zorder=2.2)   # partly / mostly cloudy outlines
    if kind == 'precip' and types is not None:   # thunderstorms: a lightning mark over each convective cell (no stripes)
        from scipy.ndimage import label, center_of_mass
        wet = np.where(fin, v, 0) >= LEV[h][0]; conv = types[1] & wet
        lab, n = label(conv)
        if n:
            sizes = np.bincount(lab.ravel())[1:]; keep = [i + 1 for i in np.argsort(-sizes)[:20] if sizes[i] >= 3]
            for (cy, cx) in center_of_mass(conv, lab, keep):
                x0, y0 = np.interp(cx, np.arange(len(lon)), X[int(round(cy))]), np.interp(cy, np.arange(len(lat)), Y[:, int(round(cx))])
                ax.add_patch(bolt(x0, y0, M.s * 1.0))
    return grab(f)


def bolt(x, y, s):
    """a lightning mark ~30 px tall, centred on (x, y); s = map units per pixel"""
    from matplotlib.patches import Polygon
    P = [(2, 15), (-7, -1), (-1, -1), (-4, -15), (7, 3), (1, 3), (5, 15)]
    return Polygon([(x + a * s, y + b * s) for a, b in P], closed=True, fc='#F4CB43', ec='#14233A', lw=1.1, zorder=4)



# ── panels (cairo, Inter) ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def cairo_rgba(draw):
    import cairocffi as cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); draw(c)
    s.flush(); a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4)
    return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]])                # BGRA (premultiplied) → RGBA premultiplied


def over(dst, rgba, premult):
    a = rgba[..., 3:4].astype(np.float32) / 255
    src = rgba[..., :3].astype(np.float32) if premult else rgba[..., :3].astype(np.float32) * a
    return (src + dst.astype(np.float32) * (1 - a)).astype(np.uint8)


def hexrgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def cairo_round():
    import cairocffi as cairo; return cairo.LINE_CAP_ROUND


def _ctx_text(c):
    import cairocffi as cairo
    def text(s, x, y, size, col, bold=False, align='l'):
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
        e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
        c.set_source_rgb(*col); c.move_to(xx, y); c.show_text(s); return e[4]
    return text


def _card(c, x, y, w, hh, r=20, a=0.96):
    import render_arctic as A
    A.rrect(c, x, y + 3, w, hh, r); c.set_source_rgba(0.08, 0.20, 0.35, 0.10); c.fill()
    A.rrect(c, x, y, w, hh, r); c.set_source_rgba(1, 1, 1, a); c.fill()


def fdate(d, L): return f"{WD[L][d.weekday()]}, {dname(d, L)}"


def header_img(L, kind, per, h, t0, t1, when, acc, unc, ip=False, run=None):
    """the header for one model step (ECMWF style): «Seshanba, 29-dekabr 2026 · 03:00 UTC (T+3)», Tashkent time smaller beside it"""
    import cairocffi as cairo
    import render_arctic as A
    X = T[L]; S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, HDR_H + 10); c = cairo.Context(S); text = _ctx_text(c)
    INK, SUB, BLUE = A.INK, A.SUB, A.BLUE_T
    _card(c, 20, 12, W - 40, HDR_H - 12)
    A.logo(c, 96, 18, 0.6)
    lay = X['precip'] if kind == 'precip' else X['temp'] if kind == 'temp' else X['fog'] if kind == 'fog' else ((X['uwind'] + f' · {WLEVEL} gPa' if L == 'uz' else X['uwind'] + f' · {WLEVEL} гПа') if WLEVEL else X['wind']) if kind == 'wind' else X['cloud']
    text(f"{X['terr'][TERR].upper()} · {lay.upper()} · {X['per'][per].upper()}", 182, 46, 17, BLUE, True)
    lt_ = when + dt.timedelta(hours=5)   # the owner, 29.12.2026: Tashkent time (UTC+5) first; the model step's UTC and T+ beside it
    w_ = text(f"{fdate(lt_.date(), L)} {lt_.year} · {lt_:%H}:00", 182, 88, 32, INK, True)
    w1 = text('UTC+5', 182 + w_ + 10, 88, 20, SUB, True)
    w2 = text(f"(T+{tplus(run, when)})" if run is not None else '', 182 + w_ + 10 + w1 + 12, 88, 22, (0.78, 0.55, 0.05), True)
    text(f"{when:%H}:00 UTC", 182 + w_ + 10 + w1 + 12 + w2 + 16, 88, 18, SUB, True)
    sub = (X['radar'] if (per == '72h' and kind == 'precip') else X['model']) + ' · ' + (acc if kind == 'precip' else X['tt'] if kind == 'temp' else X['vv'] if kind == 'fog' else (X['uww'](WLEVEL) if WLEVEL else X['ww']) if kind == 'wind' else X['cc']) + (' · ' + X['ip'] if ip else '')
    text(sub, 182, 112, 16, SUB)
    a0, b0 = t0 + dt.timedelta(hours=5), t1 + dt.timedelta(hours=5)
    text(f"{dname(a0.date(), L)} {a0:%H:%M} — {dname(b0.date(), L)} {b0:%H:%M} (UTC+5)", W - 50, 48, 19, SUB, True, 'r')
    if unc:
        s_ = X['unc']; c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(18); ww = c.text_extents(s_)[4] + 32
        A.rrect(c, W - 50 - ww, 62, ww, 34, 17); c.set_source_rgb(1.0, 0.93, 0.80); c.fill(); text(s_, W - 50 - ww / 2, 85, 18, (0.62, 0.38, 0.02), True, 'c')
        text(X['unc_note'], W - 50, 112, 14, (0.62, 0.38, 0.02), False, 'r')
    S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(HDR_H + 10, W, 4)
    return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()


class Chart:
    """the dynamics chart under the map: numeric axis with units, day lines, the uncertainty zone after day 7; the marker is added per frame"""
    def __init__(self, kind, frames, t0, t1, ser, parts, unc_t, ens=None):
        self.kind, self.frames, self.t0, self.t1, self.ser, self.parts, self.unc_t, self.ens = kind, frames, t0, t1, ser, parts, unc_t, ens
        self.span = (t1 - t0).total_seconds()
        if kind == 'temp':
            lo, hi = np.nanmin(ser), np.nanmax(ser)
            if ens is not None: lo, hi = min(lo, float(np.nanmin(ens['p10']))), max(hi, float(np.nanmax(ens['p90'])))   # the ensemble's 10–90 % band fits too
            if TERR == 'uz': lo, hi = min(lo, 0.0), max(hi, 0.0)   # the bars stand on 0 °C
            step = 2 if hi - lo <= 10 else 4 if hi - lo <= 24 else 8
            self.lo = step * math.floor((lo - 0.5) / step); self.hi = step * math.ceil((hi + 0.5) / step); self.ticks = list(np.arange(self.lo, self.hi + 0.01, step))
        elif kind == 'precip':
            top = max(0.4, float(np.nanmax(ser)) * 1.15); st = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50][min(range(9), key=lambda i: abs(top / 3 - [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50][i]))]
            self.lo, self.hi = 0.0, st * math.ceil(top / st); self.ticks = list(np.arange(0, self.hi + 1e-9, st))
        elif kind == 'fog':   # % of Uzbekistan's area with visibility under 5 km
            top = max(10.0, float(np.nanmax(ser)) * 1.15); st = 5 if top <= 25 else 10 if top <= 50 else 25
            self.lo, self.hi = 0.0, min(100.0, st * math.ceil(top / st)); self.ticks = list(np.arange(0, self.hi + 1e-9, st))
        elif kind == 'wind':
            top = max(4.0, float(np.nanmax(list(ser) + list(parts or []))) * 1.15); st = 1 if top <= 5 else 2 if top <= 10 else 5 if top <= 30 else 10 if top <= 60 else 20
            self.lo, self.hi = 0.0, st * math.ceil(top / st); self.ticks = list(np.arange(0, self.hi + 1e-9, st))
        else:
            self.lo, self.hi, self.ticks = 0.0, 100.0, [0, 25, 50, 75, 100]

    def x(self, t): return TX0 + (t - self.t0).total_seconds() / self.span * (TX1 - TX0)
    def y(self, v): return CH_Y1 - (v - self.lo) / (self.hi - self.lo) * (CH_Y1 - CH_Y0)

    def value(self, t):
        """the chart's value at time t (temperature, cloud: between the anchors; precipitation: the interval holding t)"""
        F = self.frames
        if self.kind == 'precip':
            for k, (a_, b_) in enumerate(F):
                if a_ <= t <= b_: return float(self.ser[k]), k
            return float(self.ser[-1]), len(F) - 1
        ts = [b for _, b in F]
        if (self.kind == 'temp' and TERR == 'uz') or self.kind == 'fog':   # bars: the value of the bar under the marker (the nearest model step)
            k = int(np.argmin([abs((t - x).total_seconds()) for x in ts])); return float(self.ser[k]), k
        if t <= ts[0]: return float(self.ser[0]), 0
        for k in range(len(ts) - 1):
            if ts[k] <= t <= ts[k + 1]:
                q = (t - ts[k]) / (ts[k + 1] - ts[k]); return float(self.ser[k] * (1 - q) + self.ser[k + 1] * q), k
        return float(self.ser[-1]), len(ts) - 1

    def draw_ens(self, c, L):
        """the ECMWF ensemble over the chart (14 days): temperature — the 10–90 % band of the 51 members and their mean; precipitation —
        the chance (share of the 51 members) of at least 0.2 mm in each 3-hour step, on its own 0–100 % scale at the right"""
        E = self.ens
        if E is None: return
        text = _ctx_text(c); ts = [b for _, b in self.frames]
        if self.kind == 'temp':
            xs = [self.x(t) for t in ts]
            c.move_to(xs[0], self.y(E['p90'][0]))
            for x_, v in zip(xs[1:], E['p90'][1:]): c.line_to(x_, self.y(v))
            for x_, v in zip(xs[::-1], E['p10'][::-1]): c.line_to(x_, self.y(v))
            c.close_path(); c.set_source_rgba(0.30, 0.45, 0.85, 0.22); c.fill()
            c.move_to(xs[0], self.y(E['mean'][0]))
            for x_, v in zip(xs[1:], E['mean'][1:]): c.line_to(x_, self.y(v))
            c.set_source_rgb(0.16, 0.26, 0.62); c.set_line_width(2.2); c.set_dash([6, 4]); c.stroke(); c.set_dash([])
            lab = ENSL[L]['t'].format(n=E['n'])
        else:
            xs = [self.x(a_ + (b_ - a_) / 2) for a_, b_ in self.frames]; yp = lambda p_: CH_Y1 - p_ / 100 * (CH_Y1 - CH_Y0)
            c.move_to(xs[0], yp(E['prob'][0]))
            for x_, v in zip(xs[1:], E['prob'][1:]): c.line_to(x_, yp(v))
            c.set_source_rgb(0.45, 0.20, 0.70); c.set_line_width(2.2); c.stroke()
            for v in (50, 100): text(f'{v}%', TX1 + 6, yp(v) + 5, 13, (0.45, 0.20, 0.70), True)
            lab = ENSL[L]['p'].format(n=E['n'])
        text(lab, TX1, CH_Y0 - 12, 14, (0.16, 0.26, 0.62) if self.kind == 'temp' else (0.45, 0.20, 0.70), True, 'r')

    def draw(self, c, L):
        import render_arctic as A
        text = _ctx_text(c); X = T[L]; INK, SUB = A.INK, A.SUB
        if TERR != 'uz':   # world / Europe / Asia (the owner, 25.12.2026 18:49): no chart — only the time moving and the dates under it
            yc = TL_Y; c.set_source_rgba(0.55, 0.62, 0.70, 0.35); c.set_line_width(6); c.set_line_cap(cairo_round()); c.move_to(TX0, yc); c.line_to(TX1, yc); c.stroke()
            d = (self.t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1)
            while True:
                tt = dt.datetime.combine(d, dt.time(0)) - dt.timedelta(hours=5)
                if tt >= self.t1: break
                xx = self.x(tt); c.set_source_rgba(0.08, 0.14, 0.23, 0.75); c.rectangle(xx - 1, yc - 9, 2, 18); c.fill()
                text(dname(d, L), xx, yc + 30, 15, SUB, True, 'c'); d += dt.timedelta(days=1)
            return
        title = X['chart_t'] if self.kind == 'temp' else X['chart_p'] if self.kind == 'precip' else X['chart_f'] if self.kind == 'fog' else (X['chart_uw'](WLEVEL) if WLEVEL else X['chart_w']) if self.kind == 'wind' else X['chart_c']
        self.tw0 = text(title, 56, CH_Y0 - 12, 16, INK, True)
        c.set_source_rgb(1, 1, 1); c.rectangle(TX0, CH_Y0, TX1 - TX0, CH_Y1 - CH_Y0); c.fill()
        if self.unc_t is not None:   # the uncertainty zone after day 7
            xu = self.x(self.unc_t); c.set_source_rgba(0.55, 0.62, 0.70, 0.12) if (self.kind == 'temp' and TERR == 'uz') else c.set_source_rgba(1.0, 0.78, 0.35, 0.22); c.rectangle(xu, CH_Y0, TX1 - xu, CH_Y1 - CH_Y0); c.fill()
            text(X['unc'], xu + 8, CH_Y0 + 16, 13, (0.62, 0.38, 0.02), True)
        unit = '°C' if self.kind == 'temp' else X['mm'] if self.kind == 'precip' else X['ms'] if self.kind == 'wind' else '%'
        for v in self.ticks:   # the numeric axis and its grid
            yy = self.y(v); c.set_source_rgba(0.55, 0.62, 0.70, 0.35 if v else 0.8); c.set_line_width(1); c.move_to(TX0, yy); c.line_to(TX1, yy); c.stroke()
            lab = (('+' if v > 0 else '−' if v < 0 else '') + f'{abs(v):g}') if self.kind == 'temp' else num(round(v, 2)) if self.kind in ('precip', 'fog') else f'{v:g}'
            text(lab, TX0 - 8, yy + 5, 14, SUB, True, 'r')
        CH_TEND[L] = 56 + self.tw0
        if self.kind in ('temp', 'fog'): CH_TEND[L] = 56 + self.tw0 + 10 + text('· ' + (X['vals'] if self.kind == 'temp' else X['vals_f']), 56 + self.tw0 + 10, CH_Y0 - 12, 14, SUB, False)
        if self.kind == 'temp' and self.lo < 0 < self.hi:
            c.set_source_rgb(0.08, 0.14, 0.23); c.set_line_width(1.4); c.set_dash([5, 4]); c.move_to(TX0, self.y(0)); c.line_to(TX1, self.y(0)); c.stroke(); c.set_dash([])
        d = (self.t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1)   # the day lines (Tashkent midnight) and full dates
        n_days = math.ceil(self.span / 86400); short = n_days > 8
        while True:
            tt = dt.datetime.combine(d, dt.time(0)) - dt.timedelta(hours=5)
            if tt >= self.t1: break
            xx = self.x(tt); c.set_source_rgba(0.40, 0.48, 0.58, 0.6); c.rectangle(xx - 0.6, CH_Y0, 1.2, CH_Y1 - CH_Y0 + 8); c.fill()
            text(f"{d.day}" if (short and d.day != 1 and d != (self.t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1)) else dname(d, L), xx + 4, CH_Y1 + 20, 15, SUB, True)
            d += dt.timedelta(days=1)
        F = self.frames
        if self.kind == 'precip':   # bars: rain, wet snow, snow, stacked
            cols = [hexrgb(HEX[3]), hexrgb(MHEX[4]), hexrgb(SHEX[4])]
            for k, (a_, b_) in enumerate(F):
                xa, xb = self.x(a_) + 1, self.x(b_) - 1; base = 0.0
                for part, col in zip(self.parts[k], cols):
                    if part <= 0: continue
                    c.set_source_rgb(*col); c.rectangle(xa, self.y(base + part), xb - xa, self.y(base) - self.y(base + part)); c.fill(); base += part
            self.draw_ens(c, L)
        elif self.kind == 'temp' and TERR == 'uz':   # Uzbekistan (the owner, 24.12.2026): a bar per 3-hour step from 0 °C, in the map's own class colour
            ts = [b for _, b in F]; y0 = self.y(0.0)
            for k, (b, v) in enumerate(zip(ts, self.ser)):
                half = ((ts[1] - ts[0]) if len(ts) > 1 else dt.timedelta(hours=3)) / 2
                xa, xb = self.x(max(self.t0, b - half)) + 0.8, self.x(min(self.t1, b + half)) - 0.8; v = float(v)
                ci = max(0, min(len(THEX) - 1, int(np.searchsorted(TLEV, v, side='right') - 1)))
                # the class colour, deepened so the pale classes near 0 °C stand out on white (the owner, 24.12.2026); a clear edge
                cr, cg, cb = hexrgb(THEX[ci]); tgt = (0.86, 0.55, 0.05) if v > 0 else (0.15, 0.38, 0.72); q = 0.45 if v > 0 else 0.25
                c.set_source_rgb(cr * (1 - q) + tgt[0] * q, cg * (1 - q) + tgt[1] * q, cb * (1 - q) + tgt[2] * q)
                yv = self.y(v); c.rectangle(xa, min(yv, y0), xb - xa, abs(y0 - yv)); c.fill()
                c.set_source_rgb(*((0.60, 0.38, 0.02) if v > 0 else (0.10, 0.28, 0.55))); c.set_line_width(0.9); c.rectangle(xa, min(yv, y0), xb - xa, abs(y0 - yv)); c.stroke()
            c.set_source_rgb(0.08, 0.14, 0.23); c.set_line_width(1.2); c.move_to(TX0, y0); c.line_to(TX1, y0); c.stroke()
            self.draw_ens(c, L)
        else:
            pts = [(self.x(b), self.y(float(v))) for (_, b), v in zip(F, self.ser)]
            if self.kind == 'fog':   # stacked bars: the share of the area in each reduced-visibility class (worst at the bottom)
                ts = [b for _, b in F]
                for k, b in enumerate(ts):
                    half = ((ts[1] - ts[0]) if len(ts) > 1 else dt.timedelta(hours=3)) / 2
                    xa, xb = self.x(max(self.t0, b - half)) + 0.8, self.x(min(self.t1, b + half)) - 0.8; base = 0.0
                    for ci, part in enumerate(self.parts[k][:5]):
                        if part <= 0: continue
                        c.set_source_rgb(*hexrgb(VHEX[ci])); c.rectangle(xa, self.y(base + part), xb - xa, self.y(base) - self.y(base + part)); c.fill(); base += part
                return
            if self.kind in ('cloud', 'wind'):
                c.move_to(pts[0][0], CH_Y1)
                for p in pts: c.line_to(*p)
                c.line_to(pts[-1][0], CH_Y1); c.close_path(); c.set_source_rgba(*hexrgb(WHEX[3] if self.kind == 'wind' else CHEX[5]), 0.55); c.fill()
            c.move_to(*pts[0])
            for p in pts[1:]: c.line_to(*p)
            c.set_source_rgb(*(hexrgb('#1F5FA8') if self.kind == 'temp' else hexrgb('#1F6E78') if self.kind == 'wind' else hexrgb(CHEX[9]))); c.set_line_width(2.6); c.stroke()
            if self.kind == 'wind' and self.parts:   # the gusts: the model's 10fg at each real step
                gp = [(self.x(b), self.y(float(g))) for (_, b), g in zip(F, self.parts) if np.isfinite(g)]   # only the steps where the model gives a gust
                c.move_to(*gp[0])
                for p in gp[1:]: c.line_to(*p)
                c.set_source_rgb(*hexrgb('#D73038')); c.set_line_width(1.6); c.set_dash([4, 3]); c.stroke(); c.set_dash([])
                for p in gp: c.arc(p[0], p[1], 3.2, 0, 6.2832); c.set_source_rgb(*hexrgb('#D73038')); c.fill()
                text('— ' + X['windL'].lower() + '   ', TX1 - 180, CH_Y0 - 12, 14, hexrgb('#1F6E78'), True, 'r'); text('● ' + X['gustL'] + ' (10fg)', TX1, CH_Y0 - 12, 14, hexrgb('#D73038'), True, 'r')


def footer_img(L, kind, per, h, run, res, chart, temp_range=None):
    """the footer, the same for the whole film: the legend (the map's own hex lists), the chart without its marker, the sources"""
    import cairocffi as cairo
    import render_arctic as A
    X = T[L]

    def draw(c):
        text = _ctx_text(c); INK, SUB = A.INK, A.SUB
        _card(c, 20, FOOT_Y, W - 40, H - FOOT_Y - 12)
        def cbar(x, yy, w, hh, cols, left_tri, right_tri):
            tri = hh * 0.9; n_ = len(cols); body0 = x + (tri if left_tri else 0); body1 = x + w - (tri if right_tri else 0); bw_ = (body1 - body0) / (n_ - left_tri - right_tri)
            xs = []; xc = body0
            for i, hcol in enumerate(cols):
                c.set_source_rgb(*hexrgb(hcol))
                if i == 0 and left_tri: c.move_to(body0, yy); c.line_to(x, yy + hh / 2); c.line_to(body0, yy + hh); c.close_path(); c.fill(); continue
                if i == n_ - 1 and right_tri: c.move_to(body1, yy); c.line_to(x + w, yy + hh / 2); c.line_to(body1, yy + hh); c.close_path(); c.fill(); continue
                c.rectangle(xc, yy, bw_ + 0.6, hh); c.fill(); xs.append(xc); xc += bw_
            xs.append(xc)
            c.set_source_rgba(0.08, 0.14, 0.23, 0.5); c.set_line_width(1)
            c.move_to(body0, yy); c.line_to(body1, yy)
            if right_tri: c.line_to(x + w, yy + hh / 2)
            c.line_to(body1, yy + hh); c.line_to(body0, yy + hh)
            if left_tri: c.line_to(x, yy + hh / 2)
            c.close_path(); c.stroke(); return xs
        y = FOOT_Y + 16
        if kind == 'temp':
            lo_i, hi_i = TLEV.index(temp_range[0]), TLEV.index(temp_range[1])
            cols_ = [THEX[lo_i - 1]] + THEX[lo_i:hi_i] + [THEX[hi_i]]
            edges = cbar(150, y + 4, 1600, 24, cols_, True, True)
            for e, xe in zip(TLEV[lo_i:hi_i + 1], edges):
                if e % 4 == 0: c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xe - 0.6, y + 28, 1.2, 5); c.fill(); text(('+' if e > 0 else '−' if e < 0 else '') + str(abs(e)), xe, y + 50, 16, INK, True, 'c')
            if temp_range[0] < 0 < temp_range[1]: c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(edges[TLEV[lo_i:hi_i + 1].index(0)] - 1.5, y, 3, 32); c.fill()
            text('°C', 1770, y + 22, 17, INK, True)
        elif kind == 'precip':
            lev = LEV[h]
            for r_, (nm, hx) in enumerate([(X['rainL'], HEX), (X['mixL'], MHEX), (X['snowL'], SHEX)]):
                yy = y - 6 + r_ * 20; text(nm, 176, yy + 14, 15, INK, True, 'r'); edges = cbar(186, yy, 900, 17, hx, False, True)
            for v, xe in zip(lev, edges): text(num(v), xe, y - 6 + 3 * 20 + 12, 15, INK, True, 'c')
            text(X['unit_p'](h), 186 + 900 + 14, y + 40, 16, INK, True)
            xr = 1330; P_ = [(2, 15), (-7, -1), (-1, -1), (-4, -15), (7, 3), (1, 3), (5, 15)]
            c.move_to(xr + 12 + P_[0][0], y + 18 - P_[0][1])
            for a_, b_ in P_[1:]: c.line_to(xr + 12 + a_, y + 18 - b_)
            c.close_path(); c.set_source_rgb(*hexrgb('#F4CB43')); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(1.1); c.stroke()
            text(X['tstmL'], xr + 32, y + 24, 14, INK, True); text(X['snowNote'], xr, y + 52, 13, SUB)
            c.set_source_rgba(*hexrgb('#748293'), 0.45); c.rectangle(xr, y - 12, 22, 12); c.fill(); text(X['cloudNote'], xr + 30, y - 2, 13, SUB, True)
        elif kind == 'fog':
            edges = cbar(186, y + 4, 1080, 24, VHEX, False, False); text(X['fogL'], 176, y + 22, 14, INK, True, 'r')
            for lab, xe in zip(VLAB if L == 'uz' else [x.replace('km', 'км').replace(' m', ' м') for x in VLAB], edges): text(lab, xe, y + 50, 15, INK, True, 'c')
            text(X['clear'], 186 + 1080 + 18, y + 22, 15, SUB, True)
        elif kind == 'wind':
            lv_, hx_ = wpal(); edges = cbar(186, y + 4, 1100, 24, hx_, False, True); text(X['windL'], 176, y + 22, 14, INK, True, 'r')
            for v, xe in zip(lv_, edges): text(f'{v}', xe, y + 50, 16, INK, True, 'c')
            text(X['ms'], 186 + 1100 + 14, y + 22, 17, INK, True); text(X['wnote'], 186 + 1100 + 80, y + 22, 14, SUB)
        else:
            edges = cbar(186, y + 4, 1100, 24, CHEX, False, False); text(X['cloudL'], 176, y + 22, 14, INK, True, 'r')
            for v, xe in zip(CLEV + [100], edges): text(f'{v}', xe, y + 50, 16, INK, True, 'c')
            text('%', 186 + 1100 + 14, y + 22, 17, INK, True)
        chart.draw(c, L)
        text(X['src']('0,1°' if res == '0p1' else '0,25°', run), 56, H - 22, 14, INK, True)
        text(X['note'] + ' · @osmon_obhavo · @ObHavo_ECMWF_bot', W - 50, H - 22, 14, SUB, False, 'r')
    return cairo_rgba(draw)


_PILLS = {}


def pill(s, dark=True, size=15, signed=False):
    """a small rounded tag (cached): dark with white text (the chart's value) or white with dark text (a centre's value);
    signed: the value's colour by its sign — below zero blue, above orange, zero neutral (the world/Europe/Asia maps, the owner 25.12.2026)"""
    key = (s, dark, size, signed)
    if key in _PILLS: return _PILLS[key]
    import cairocffi as cairo
    import render_arctic as A
    m = cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10); c = cairo.Context(m); c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    w = int(c.text_extents(s)[4]) + 18; hh = size + 11
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, hh); c = cairo.Context(S)
    A.rrect(c, 0.5, 0.5, w - 1, hh - 1, hh / 2 - 1); c.set_source_rgb(*((0.08, 0.14, 0.23) if dark else (1, 1, 1))); c.fill_preserve()
    if not dark: c.set_source_rgba(0.08, 0.14, 0.23, 0.35); c.set_line_width(1); c.stroke()
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); c.set_source_rgb(*((1, 1, 1) if dark else hexrgb(('#1F5FA8' if s[:1] in '−-' else '#D9620F' if s[:1] == '+' else '#4A5E72') if signed else '#1F5FA8')))
    c.move_to(9, hh / 2 + size * 0.36); c.show_text(s); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(hh, S.get_stride() // 4, 4)[:, :w]
    _PILLS[key] = np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy(); return _PILLS[key]


def paste(im, rgba, x, y):
    """premultiplied RGBA onto RGB, clipped to the frame"""
    hh, ww = rgba.shape[:2]; x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + ww), min(H, y + hh)
    if x1 <= x0 or y1 <= y0: return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:4].astype(np.float32) / 255
    im[y0:y1, x0:x1] = (s[..., :3].astype(np.float32) + im[y0:y1, x0:x1].astype(np.float32) * (1 - a)).astype(np.uint8)


# ── one video ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def weather_levels(Dz, steps, ends, h, UZm, have, point=False):
    """one dict per real step for the sound: rain 0…1 (how much of Uzbekistan gets precipitation and how heavy), snow (most of it
    falls as snow), storm (a convective cell over Uzbekistan), wind 0…1 (the strongest tenth of 10 m wind over Uzbekistan)"""
    out = []
    for s in ends:
        i, j = steps.index(s), steps.index(s - h)
        if 'tp' not in have: out.append(dict(rain=0.0, snow=False, storm=0.0, wind=0.0)); continue
        v = np.nan_to_num((Dz['tp'][i] - Dz['tp'][j]) * 1000.0)[UZm] * (3.0 / h); v[v < 0] = 0            # mm per 3 h
        wet = float(np.mean(v >= 0.2)); heavy = float(np.percentile(v, 95))
        if point: mm = float(v.mean()); rain = float(np.clip(0.25 + 0.75 * mm / 3.0, 0, 1)) if mm >= 0.1 else 0.0   # Tashkent: light rain heard, 3 mm / 3 h full
        else: rain = float(np.clip(0.65 * wet / 0.35 + 0.35 * heavy / 4.0, 0, 1)) if wet > 0.02 else 0.0
        snow = False
        if 'sf' in have and v.sum() > 0:
            sw = np.nan_to_num((Dz['sf'][i] - Dz['sf'][j]) * 1000.0)[UZm] * (3.0 / h); snow = bool(np.clip(sw, 0, None).sum() / v.sum() >= 0.5)
        storm = 0.0
        if 'cp' in have and 'mucape' in have:
            c = np.nan_to_num((Dz['cp'][i] - Dz['cp'][j]) * 1000.0)[UZm] * (3.0 / h)
            storm = 1.0 if np.any((c >= 0.5 * np.maximum(v, 1e-6)) & (np.nan_to_num(Dz['mucape'][i])[UZm] >= 300) & (v >= 1)) else 0.0
        wind = 0.0
        if '10u' in have and '10v' in have:
            ws = np.hypot(np.nan_to_num(Dz['10u'][i]), np.nan_to_num(Dz['10v'][i]))[UZm]; wind = float(np.clip((np.percentile(ws, 90) - 2) / 10, 0, 1))
        out.append(dict(rain=rain, snow=snow, storm=storm, wind=wind))
    return out


def fsl_vis(Dz, i):
    """the calculated visibility (km) of one step: NOAA FSL / Doran — vis[m] = 1609·6000·(T − Td) / RH^1.75, raised where the 10 m
    wind is ≥ 3 m/s (wind mixes fog away): × (1 + (w − 3)), capped at 20 km. The same estimate as the fog posts (tools/fog/fog_data.py);
    IFS open data has no visibility field, so the film says «calculated, not an observation»."""
    T = Dz['2t'][i] - 273.15; Td = np.minimum(Dz['2d'][i] - 273.15, T)
    rh = 100 * np.exp(17.625 * Td / (243.04 + Td)) / np.exp(17.625 * T / (243.04 + T))
    v = 1609 * 6000 * (T - Td) / np.maximum(rh, 1) ** 1.75
    if '10u' in Dz and '10v' in Dz: w = np.hypot(Dz['10u'][i], Dz['10v'][i]); v = v * np.where(w >= 3, 1 + (w - 3), 1)
    return smooth(np.clip(v / 1000.0, 0, 20).astype(np.float32))


import json
def TW_clean(x):
    import re
    return re.sub(r'\s*\(.*?\)\s*$', '', x or '').replace('ʻ', '‘').strip()


GROUPS = {'north': ['qq', 'xo'], 'centre': ['nv', 'bu', 'sa', 'ji'], 'south': ['qa', 'su'], 'east': ['an', 'na', 'fe'], 'tash': ['tc', 'to', 'si']}


def summary(kind, frames, F, cent, ser, parts):
    """the facts for the post's text, from the film's own data: per region group (Uzbekistan) or per value city (world), and the main
    changes. Times are UTC ISO; values rounded; nothing that the film does not show."""
    ts = [b.strftime('%Y-%m-%dT%H:%MZ') for _, b in frames]
    def day(i): return (frames[i][1] + dt.timedelta(hours=5)).strftime('%Y-%m-%d')
    out = dict(kind=kind, first=ts[0], last=ts[-1])
    keys = list(cent[0].keys()) if cent else []
    if TERR == 'uz':
        out['groups'] = {}
        for g, ks in GROUPS.items():
            vals = [[c[k] for k in ks if k in c and np.isfinite(c[k])] for c in cent]
            if kind == 'temp': out['groups'][g] = dict(min=round(min(min(v) for v in vals if v), 1), max=round(max(max(v) for v in vals if v), 1))
            elif kind == 'precip': out['groups'][g] = dict(sum=round(float(np.mean([float(np.nansum([c[k] for c in cent])) for k in ks])), 1), max3=round(float(np.nanmax([np.nanmax(v) for v in vals if v] or [0])), 1))   # held 3-hour slots are NaN: skipped
            elif kind == 'cloud': out['groups'][g] = dict(mean=int(round(np.mean([np.mean(v) for v in vals if v]))))
            else: out['groups'][g] = dict(low=round(min(min(v) for v in vals if v), 2), hours=3 * sum(1 for v in vals if v and min(v) < 1))
    else:
        tot = {k: (sum(c[k] for c in cent) if kind == 'precip' else None) for k in keys}
        if kind == 'temp':
            hi = max(keys, key=lambda k: max(c[k] for c in cent)); lo = min(keys, key=lambda k: min(c[k] for c in cent))
            out['cities'] = dict(hot=[hi, round(max(c[hi] for c in cent), 1)], cold=[lo, round(min(c[lo] for c in cent), 1)])
        elif kind == 'precip': out['cities'] = dict(wet=[[k, round(tot[k], 1)] for k in sorted(keys, key=lambda k: -tot[k])[:3]])
        elif kind == 'cloud': out['cities'] = dict(clear=min(keys, key=lambda k: np.mean([c[k] for c in cent])), dull=max(keys, key=lambda k: np.mean([c[k] for c in cent])))
        used = set(json.dumps(out['cities'], ensure_ascii=False).split('"')) if out.get('cities') else set()
        out['names'] = {ck: [TW_clean(uz), TW_clean(ru)] for ck, lo, la, uz, ru, *_ in CENTRES if ck in used}
    # the series of the chart (Tashkent for Uzbekistan's temperature / precipitation / cloud; area share for fog; land mean elsewhere)
    days = {}
    for i, v in enumerate(ser): days.setdefault(day(i), []).append(float(v))
    if kind == 'temp':
        dm = {d: [round(min(v), 1), round(max(v), 1)] for d, v in days.items()}; out['days'] = dm
        ds = sorted(dm); ch = [(ds[i + 1], round((dm[ds[i + 1]][1] - dm[ds[i]][1]), 1)) for i in range(len(ds) - 1)]
        if ch: big = max(ch, key=lambda x: abs(x[1])); out['change'] = dict(day=big[0], dmax=big[1])
        out['frost_first'] = next((ts[i] for i, v in enumerate(ser) if v <= -5), None)
    elif kind == 'precip':
        out['days'] = {d: round(sum(v), 1) for d, v in days.items()}
        if parts: out['snow_share'] = round(sum(p[2] + 0.5 * p[1] for p in parts) / max(1e-6, sum(sum(p) for p in parts)), 2)
        wet = max(out['days'], key=lambda d: out['days'][d]); out['wettest'] = [wet, out['days'][wet]]
    elif kind == 'cloud': out['days'] = {d: int(round(np.mean(v))) for d, v in days.items()}
    else:
        out['days'] = {d: int(round(max(v))) for d, v in days.items()}; mi = int(np.argmax(ser)); out['peak'] = [ts[mi], int(round(ser[mi]))]
    return out


def to_3h(Dz):
    """ECMWF gives 3-hour steps to 144 h and 6-hour steps after. The owner, 29.12.2026: no computed intermediate state is shown as a model
    forecast — a 3-hour slot the model does not give holds the previous REAL state (instantaneous fields), is marked in the header and in the
    frame report; the accumulations there are left empty (NaN), so a 6-hour total is shown as a 6-hour total (see the precipitation loop)."""
    steps = list(map(int, Dz['steps'])); new = list(range(0, steps[-1] + 1, 3))
    if new == steps: return Dz
    D = {k: Dz[k] for k in Dz.files} if hasattr(Dz, 'files') else dict(Dz)
    for k, v in D.items():
        if not (isinstance(v, np.ndarray) and v.ndim == 3 and v.shape[0] == len(steps)): continue
        out = np.empty((len(new),) + v.shape[1:], np.float32)
        for n_, s in enumerate(new):
            if s in steps: out[n_] = v[steps.index(s)]; continue
            i = max(j for j, x in enumerate(steps) if x < s)
            out[n_] = np.nan if k in ('tp', 'sf', 'cp') else v[i]   # held, never blended
        D[k] = out
    INTERP.update(s for s in new if s not in steps); D['steps'] = np.array(new)
    print('3-hour slots:', len(new), '·', len(INTERP), 'slots without a model step (held previous state, marked)', flush=True)
    return D


def to_local3(Dz):
    """Platform 5.0 demo (the owner, 28.12.2026): the films step through Tashkent clock times 00:00, 03:00, 06:00 … (UTC+5). ECMWF's 3-hour
    steps fall on 02, 05, 08 … Tashkent time, so every shown moment is a linear time interpolation between the two model steps around it
    (cumulative precipitation too, so a 3-hour total is the matching share of the two model intervals); every step is marked on screen."""
    run = dt.datetime.fromisoformat(str(Dz['run']).replace('Z', '')); steps = list(map(int, Dz['steps']))
    off = (-(run.hour + 5)) % 3; new = [s for s in range(off, steps[-1] + 1, 3) if s >= steps[0]]
    D = {k: Dz[k] for k in Dz.files} if hasattr(Dz, 'files') else dict(Dz)
    for k, v in D.items():
        if not (isinstance(v, np.ndarray) and v.ndim == 3 and v.shape[0] == len(steps)): continue
        out = np.empty((len(new),) + v.shape[1:], np.float32)
        for n_, s in enumerate(new):
            if s in steps: out[n_] = v[steps.index(s)]; continue
            i = max(j for j, x in enumerate(steps) if x < s); q = (s - steps[i]) / (steps[i + 1] - steps[i])
            out[n_] = (v[i + 1] if q >= 0.5 else v[i]) if k == 'ptype' else v[i] * (1 - q) + v[i + 1] * q
        D[k] = out
    INTERP.update(s for s in new if s not in steps); D['steps'] = np.array(new)
    for L_, t_ in (('uz', 'Toshkent vaqti bo‘yicha 3 soatlik: model qadamlari orasida interpolyatsiya'), ('ru', 'шаг 3 часа по ташкентскому времени: интерполяция между шагами модели')): T[L_]['ip'] = t_
    print('Tashkent-clock steps:', len(new), '·', len(INTERP), 'interpolated', flush=True)
    return D


def build_steps(Dz, per, now, kind='precip'):
    run = dt.datetime.fromisoformat(str(Dz['run']).replace('Z', '')); steps = list(map(int, Dz['steps'])); P = PER[per]; h = P['dt']
    ends = [s for s in steps if s - h in steps and run + dt.timedelta(hours=s) > now and (h == 6 and s % 6 == 0 or h == 3)]
    ends = ends[:P['n'] + (1 if kind != 'precip' else 0)]   # the owner, 29.12.2026: 72 h = 25 states / 24 intervals, 7 d = 57 / 56, 14 d = 113 / 112
    return run, h, ends



# ── the motion between real steps ─────────────────────────────────────────────────────────────────────────────────────────────────
# The model steps are the anchors: the video shows step k exactly at its moment. Between two steps the zones are MOVED along the
# optical flow found between the two real fields (as radar loops are interpolated), then re-drawn on the same fixed classes — the classes
# never fade or mix colours; only their outlines travel. The header names the real step the picture is closest to.
def smooth(v):
    from scipy.ndimage import gaussian_filter
    fin = np.isfinite(v); a = gaussian_filter(np.where(fin, v, 0), 0.8); w = gaussian_filter(fin.astype(np.float32), 0.8)
    return np.where(fin, a / np.maximum(w, 1e-6), np.nan)


def flow(a, b):
    import cv2
    lo_, hi_ = np.nanmin([np.nanmin(a), np.nanmin(b)]), np.nanmax([np.nanmax(a), np.nanmax(b)])
    def u8(x): x = np.nan_to_num(x, nan=lo_); return np.clip((x - lo_) / max(1e-6, hi_ - lo_) * 255, 0, 255).astype(np.uint8)
    return cv2.calcOpticalFlowFarneback(u8(a), u8(b), None, 0.5, 4, 21, 3, 7, 1.5, 0)


def warp(a, f, q):
    import cv2
    hh, ww = a.shape; gx, gy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
    return cv2.remap(np.nan_to_num(a).astype(np.float32), gx - q * f[..., 0], gy - q * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def between(A, B, F, q):
    if q <= 0 or B is None: return A
    import cv2
    a = warp(A, F, q); b = warp(B, -F, 1 - q); out = (1 - q) * a + q * b
    nan = np.isnan(A) if q < 0.5 else np.isnan(B)
    return np.where(nan, np.nan, out)


CTX = {}
UZ = None
_TAGS = {}


def cursor_tag(s):
    """a dark pill with the time in white (cached per text)"""
    if s in _TAGS: return _TAGS[s]
    import cairocffi as cairo
    import render_arctic as A
    m = cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10); c = cairo.Context(m); c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15)
    w = int(c.text_extents(s)[4]) + 24; hh = 26
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, hh); c = cairo.Context(S)
    A.rrect(c, 0, 0, w, hh, 13); c.set_source_rgb(0.08, 0.14, 0.23); c.fill()
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15); c.set_source_rgb(1, 1, 1); c.move_to(12, 18); c.show_text(s)
    S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(hh, S.get_stride() // 4, 4)[:, :w]
    _TAGS[s] = np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy(); return _TAGS[s]


def uz_mask(lon, lat):
    """the grid nodes inside Uzbekistan (the one Osmon border set)"""
    import json
    from matplotlib.path import Path as MP
    LO, LA = np.meshgrid(lon, lat); P = np.c_[LO.ravel(), LA.ravel()]; m = np.zeros(len(P), bool)
    for ring in json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))['uz']: m |= MP(np.asarray(ring)).contains_points(P)
    return m.reshape(LO.shape)


def chart(frames, t0, t1, tot, snow, kind):
    """the bars of the live chart as two pictures (lit and faded), CH_Y1 − CH_Y0 high, TX1 − TX0 wide"""
    import cv2
    hh, ww = CH_Y1 - CH_Y0, TX1 - TX0; img = np.full((hh, ww, 3), 255, np.uint8); span = (t1 - t0).total_seconds()
    top = max(0.5 if kind == 'precip' else 100, max(np.nan_to_num(tot)) * 1.15) if kind == 'precip' else 100
    if kind == 'temp':
        vals = np.nan_to_num(np.asarray(tot, float)); lo_, hi_ = min(0.0, vals.min() - 1), max(0.0, vals.max() + 1); yz = int((hi_ - 0) / (hi_ - lo_) * (hh - 4)) + 2
        cv2.line(img, (0, yz), (ww, yz), (120, 130, 145), 1)
        for k, (a_, b_) in enumerate(frames):
            d = (frames[1][1] - frames[0][1]) if len(frames) > 1 else dt.timedelta(hours=3); a_, b_ = b_ - d / 2, b_ + d / 2
            xa = int((max(a_, t0) - t0).total_seconds() / span * ww) + 1; xb = int((min(b_, t1) - t0).total_seconds() / span * ww) - 1
            v = float(vals[k]); yv = int((hi_ - v) / (hi_ - lo_) * (hh - 4)) + 2
            ci = int(np.searchsorted(TLEV, v, side='right') - 1); col = tuple(int(THEX[ci][i:i + 2], 16) for i in (1, 3, 5))
            cv2.rectangle(img, (xa, min(yv, yz)), (xb, max(yv, yz)), col, -1)
        faded = (img.astype(np.float32) * 0.30 + 255 * 0.70).astype(np.uint8)
        return img, faded
    cv2.line(img, (0, hh - 1), (ww, hh - 1), (200, 208, 218), 1)
    for k, (a_, b_) in enumerate(frames):
        if kind == 'cloud':
            d = (frames[1][1] - frames[0][1]) if len(frames) > 1 else dt.timedelta(hours=3); a_, b_ = b_ - d / 2, b_ + d / 2
        xa = int((max(a_, t0) - t0).total_seconds() / span * ww) + 1; xb = int((min(b_, t1) - t0).total_seconds() / span * ww) - 1
        v = float(np.nan_to_num(tot[k])); yv = int(hh - 1 - v / top * (hh - 4))
        if kind == 'precip':
            sv = float(np.nan_to_num(snow[k])) if snow is not None else 0.0; ys = int(hh - 1 - (v - sv) / top * (hh - 4))
            cv2.rectangle(img, (xa, ys), (xb, hh - 2), (25, 117, 172), -1)                  # rain (bottom)
            if sv > 0: cv2.rectangle(img, (xa, yv), (xb, ys), (126, 68, 188), -1)            # snow (on top)
        else:
            cv2.rectangle(img, (xa, yv), (xb, hh - 2), (109, 136, 165), -1)
    faded = (img.astype(np.float32) * 0.30 + 255 * 0.70).astype(np.uint8)
    return img, faded


def merge(layers):
    """several full-frame layers into one premultiplied RGBA (each given as (rgba, premultiplied?))"""
    rgb = np.zeros((H, W, 3), np.float32); al = np.zeros((H, W, 1), np.float32)
    for L_, pre in layers:
        a = L_[..., 3:4].astype(np.float32) / 255; c = L_[..., :3].astype(np.float32) * (1 if pre else a)
        rgb = c + rgb * (1 - a); al = a + al * (1 - a)
    return np.dstack([np.clip(rgb, 0, 255), np.clip(al * 255, 0, 255)]).astype(np.uint8)


def mmtxt(v):
    v = max(0.0, float(v))
    return '0 mm' if v < 0.05 else (f'{v:.1f}'.replace('.', ',') + ' mm') if v < 10 else f'{v:.0f} mm'


def cval(v):
    r = int(round(v)); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}°'


def wind_caption(L, terr, per, cen, times, names, res):
    """the text under a wind film (uz / ru), only from the film's own centre values (10 m wind speed of each real step)"""
    import editorial as ED
    loc_ = lambda t: dt.datetime.fromisoformat(t[:-1]) + dt.timedelta(hours=5)
    keys = [k_ for k_ in (cen[0] if cen else {}) if k_ in names]
    nm = lambda k_: names[k_][0 if L == 'uz' else 1]
    mx = {k_: max(c[k_] for c in cen) for k_ in keys}; mean = {k_: float(np.mean([c[k_] for c in cen])) for k_ in keys}
    top = sorted(keys, key=lambda k_: -mx[k_])[:4]
    a, b = loc_(times[0]), loc_(times[-1]); X = T[L]
    per_ = f"{fdate(a.date(), L)} {a:%H:%M} — {fdate(b.date(), L)} {b:%H:%M}"
    terr_ = (X['terr'].get(terr) if isinstance(X.get('terr'), dict) else None) or terr
    lay_ = (X['uwind'] + (f' · {WLEVEL} gPa' if L == 'uz' else f' · {WLEVEL} гПа')) if WLEVEL else X['wind']
    head = f"💨 <b>{terr_} · {lay_} · {X['per'][per]}</b>\n{per_}"
    out = [head]
    if top:
        k0 = top[0]; i0 = int(np.argmax([c[k0] for c in cen])); t0 = loc_(times[i0])
        out.append('<blockquote>' + (f"Eng kuchli shamol: {nm(k0)} — {mx[k0]:.0f} m/s ({fdate(t0.date(), L)}, {t0:%H:%M})." if L == 'uz' else
                                      f"Самый сильный ветер: {nm(k0)} — {mx[k0]:.0f} м/с ({fdate(t0.date(), L)}, {t0:%H:%M}).") + '</blockquote>')
        out.append(('<b>Eng shamolli joylar (eng yuqori / o‘rtacha):</b>' if L == 'uz' else '<b>Самые ветреные места (макс. / средн.):</b>') + '\n' +
                   '\n'.join(f"• {nm(k_)}: {mx[k_]:.0f} / {mean[k_]:.0f} {X['ms']}" for k_ in top))
    tk = 'tc' if 'tc' in keys else 'ca:tc' if 'ca:tc' in keys else 'Tashkent' if 'Tashkent' in keys else None
    if tk and tk not in top: out.append((f"🇺🇿 Toshkentda: o‘rtacha {mean[tk]:.0f} m/s, eng kuchli {mx[tk]:.0f} m/s." if L == 'uz' else f"🇺🇿 В Ташкенте: в среднем {mean[tk]:.0f} м/с, максимум {mx[tk]:.0f} м/с."))
    if WLEVEL: out.append(f'<i>Shamol tezligi — {WLEVEL} gPa sathida, model qadamlaridagi qiymatlar.</i>' if L == 'uz' else f'<i>Скорость ветра на уровне {WLEVEL} гПа, значения на шагах модели.</i>')
    else: out.append(('<i>Shamol tezligi — 10 m balandlikda, model qadamlaridagi qiymatlar (zarbalar emas).</i>' if L == 'uz' else '<i>Скорость ветра на высоте 10 м, значения на шагах модели (не порывы).</i>'))
    out.append(f"<i>{'Manba' if L == 'uz' else 'Источник'}: ECMWF IFS {'0,1°' if res == '0p1' else '0,25°'}</i>")
    c = '\n\n'.join(out) + '\n\n' + ED.FOOT
    return c


def particles(C, jobs):
    """Wind Engine 7.0: the particles live through the whole film — RK2 (midpoint) steps in the time-interpolated 10 m wind, each with
    its own age; a particle that ends its life or leaves the map is reborn at the next point of a fixed low-discrepancy sequence (no
    random re-seeding, no reset at a model step). Returns for every frame the trails (pixels) and their opacities."""
    M = C['M']; lon, lat = C['lon'], C['lat']; nst = len(C['UV'])
    N = 2200 if TERR == 'uz' else 3600; LIFE, TAIL = 110, 30
    x0, x1, y0, y1 = M.ext; inv = __import__('pyproj').Transformer.from_crs(M.tr.target_crs, 'EPSG:4326', always_xy=True)
    yb0, yb1 = y1 - (HDR_H / H) * (y1 - y0), y1 - (FOOT_Y / H) * (y1 - y0)
    g1, g2 = 0.7548776662466927, 0.5698402909980532; seq = [0]
    def seed(nn):   # the R2 sequence: even cover, deterministic
        i = np.arange(seq[0], seq[0] + nn) + 1; seq[0] += nn
        X = x0 + ((0.5 + g1 * i) % 1) * (x1 - x0); Y = yb1 + ((0.5 + g2 * i) % 1) * (yb0 - yb1); a_, b_ = inv.transform(X, Y); return np.asarray(a_, float), np.asarray(b_, float)
    jl = (lambda a: np.interp(a, lat, np.arange(len(lat)))) if lat[0] < lat[-1] else (lambda a: len(lat) - 1 - np.interp(a, lat[::-1], np.arange(len(lat))))
    def sample(A, lo_, la_):
        x = np.interp(lo_, lon, np.arange(len(lon))); y = jl(la_); i0 = np.clip(x.astype(int), 0, len(lon) - 2); j0 = np.clip(y.astype(int), 0, len(lat) - 2); dx, dy = x - i0, y - j0
        return np.nan_to_num(A[j0, i0] * (1 - dx) * (1 - dy) + A[j0, i0 + 1] * dx * (1 - dy) + A[j0 + 1, i0] * (1 - dx) * dy + A[j0 + 1, i0 + 1] * dx * dy)
    def wind(k, q, lo_, la_):
        U0, V0 = C['UV'][k]; U1, V1 = C['UV'][min(k + 1, nst - 1)]
        return sample(U0, lo_, la_) * (1 - q) + sample(U1, lo_, la_) * q, sample(V0, lo_, la_) * (1 - q) + sample(V1, lo_, la_) * q
    dts = (1.1 if WLEVEL else 3.2) * M.s / 10.0                       # 10 m/s ≈ 3.2 px per frame at 10 m (aloft 1.1 px: the jets stay readable), speed proportional
    def step(k, q, lo_, la_, h):   # RK2 midpoint in lon / lat
        u, v = wind(k, q, lo_, la_); c_ = np.maximum(0.15, np.cos(np.radians(la_)))
        lm, am = lo_ + 0.5 * h * u / (111e3 * c_), la_ + 0.5 * h * v / 111e3
        u2, v2 = wind(k, q, lm, am); c2 = np.maximum(0.15, np.cos(np.radians(am)))
        return lo_ + h * u2 / (111e3 * c2), la_ + h * v2 / 111e3, np.hypot(u2, v2)
    lo_, la_ = seed(N); age = (np.arange(N) * 37) % LIFE; hist = np.full((TAIL, N, 2), np.nan, np.float32); out = []
    for k, q, f in jobs:
        lo_, la_, sp = step(k, q, lo_, la_, dts)
        px, py = M.px(lo_, la_); px, py = np.asarray(px, float), np.asarray(py, float)
        gone = (age >= LIFE) | ~np.isfinite(px) | (px < -20) | (px > W + 20) | (py < HDR_H - 10) | (py > FOOT_Y + 10) | (lo_ < lon.min()) | (lo_ > lon.max()) | (la_ < lat.min()) | (la_ > lat.max()) | (sp < 0.15)
        if gone.any():
            a_, b_ = seed(int(gone.sum())); lo_[gone], la_[gone] = a_, b_; age[gone] = 0; hist[:, gone] = np.nan
            p2 = M.px(a_, b_); px[gone], py[gone] = np.asarray(p2[0]), np.asarray(p2[1])
        hist = np.roll(hist, 1, 0); hist[0, :, 0], hist[0, :, 1] = px, py; age += 1
        fade = np.clip(np.minimum(age / 12.0, (LIFE - age) / 12.0), 0, 1) * np.clip(0.35 + sp / 12.0, 0.35, 1.0)
        out.append((hist.copy(), fade.astype(np.float32)))
    return out


def draw_particles(m, PT, fi):
    """the trails of frame fi, soft (the owner, 29.12.2026: no arrow look): long hair-thin lines, no heavy head, the opacity fading
    smoothly along the trail and with the particle's age, slightly softened; a calm slate tone that sits on the colour classes"""
    import cv2
    hist, fade = PT[fi]; TAIL = hist.shape[0]; a = np.zeros(m.shape[:2], np.float32)
    ok = np.isfinite(hist[:2]).all(axis=(0, 2)) & (fade > 0.02)
    for seg in range(TAIL - 1):
        P0, P1 = hist[seg], hist[seg + 1]; good = ok & np.isfinite(P1).all(1)
        if not good.any(): break
        w = (1 - seg / (TAIL - 1)) ** 1.6 * 0.42                           # head 0.42 → tail 0, no thick head
        lines = np.stack([P0[good], P1[good]], 1).astype(np.int32)
        for val in (0.25, 0.5, 0.75, 1.0):
            sel = (fade[good] > val - 0.25) & (fade[good] <= val)
            if sel.any(): cv2.polylines(a, list(lines[sel]), False, float(w * val), 1, cv2.LINE_AA)
    a = cv2.GaussianBlur(a, (0, 0), 0.6) * 1.15                             # a touch of softness
    a3 = np.clip(a, 0, 0.5)[..., None]; ink = np.array([46, 62, 86], np.float32)
    m[...] = (m.astype(np.float32) * (1 - a3) + ink * a3).astype(np.uint8)


def streaks(m, C, k, q):
    """the wind's direction: short trails carried by the model's 10 m wind (u, v of the two real steps, blended in time), stateless — each
    particle is born at its own phase and moves along the flow, so consecutive frames continue the same trails (no random flicker)"""
    import cv2
    U0, V0 = C['UV'][k]; U1, V1 = C['UV'][min(k + 1, len(C['UV']) - 1)]; U = U0 * (1 - q) + U1 * q; V = V0 * (1 - q) + V1 * q
    lon, lat = C['lon'], C['lat']; M = C['M']
    fr = (k + q) * C['hold'] * FPS; N = 1700 if TERR == 'uz' else 3200; LIFE, TAIL = 48, 9
    rng = np.random.default_rng(7); off = rng.uniform(0, LIFE, N)
    g = np.floor((fr + off) / LIFE); age = ((fr + off) % LIFE).astype(int)
    h1 = (np.arange(N) * 7919 + g * 104729) % 1e6 / 1e6; h2 = (np.arange(N) * 6271 + g * 130363 + 17) % 1e6 / 1e6
    x0, x1, y0, y1 = M.ext; xs = x0 + h1 * (x1 - x0); ys = y1 - (0.08 + 0.80 * h2) * (y1 - y0)   # seeds spread over the map band
    inv = __import__('pyproj').Transformer.from_crs(M.tr.target_crs, 'EPSG:4326', always_xy=True)
    lo, la = inv.transform(xs, ys); lo, la = np.asarray(lo, float), np.asarray(la, float)
    dts = 3.2 * M.s / 10.0                                   # 10 m/s ≈ 3 px per frame
    li = lambda a: np.interp(a, lon, np.arange(len(lon))); lj = lambda a: np.interp(a, lat, np.arange(len(lat))) if lat[0] < lat[-1] else (len(lat) - 1 - np.interp(a, lat[::-1], np.arange(len(lat))))
    def uv(lo_, la_):
        x = li(lo_); y = lj(la_); x0_, y0_ = np.clip(x.astype(int), 0, len(lon) - 2), np.clip(y.astype(int), 0, len(lat) - 2); dx, dy = x - x0_, y - y0_
        f = lambda A: A[y0_, x0_] * (1 - dx) * (1 - dy) + A[y0_, x0_ + 1] * dx * (1 - dy) + A[y0_ + 1, x0_] * (1 - dx) * dy + A[y0_ + 1, x0_ + 1] * dx * dy
        return np.nan_to_num(f(U)), np.nan_to_num(f(V))
    path = []
    amax = age.max() if N else 0
    for st in range(amax + 1):
        live = st <= age
        if st >= 1:
            u, v = uv(lo, la); cl = np.maximum(0.2, np.cos(np.radians(la)))
            lo = np.where(live, lo + u * dts / (111e3 * cl), lo); la = np.where(live, la + v * dts / 111e3, la)
        if st >= 0: path.append((lo.copy(), la.copy()))
    P = np.stack([np.stack(M.px(a, b), -1) for a, b in path])           # steps × N × 2 (pixels)
    lay = np.zeros_like(m); alpha = np.zeros(m.shape[:2], np.float32)
    inside = (lon.min() < lo) & (lo < lon.max()) & (lat.min() < la) & (la < lat.max())
    for i in np.where(inside & (age >= 2))[0]:
        a_ = age[i]; seg = P[max(0, a_ - TAIL):a_ + 1, i]
        if not np.isfinite(seg).all(): continue
        fade = min(1.0, a_ / 8.0, (LIFE - a_) / 8.0)
        cv2.polylines(lay, [seg.astype(np.int32)], False, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.polylines(alpha[..., None].repeat(1, 2) if False else alpha, [seg.astype(np.int32)], False, float(0.85 * fade), 1, cv2.LINE_AA)
    a3 = (alpha * 0.9)[..., None]; ink = np.array([22, 34, 52], np.float32)
    m[...] = (m.astype(np.float32) * (1 - a3) + ink * a3).astype(np.uint8)


def nonan(o):
    """JSON for the bot: NaN / inf are not JSON (the bot could not read the whole file, 29.12.2026) — they become null"""
    if isinstance(o, float): return o if math.isfinite(o) else None
    if isinstance(o, dict): return {k: nonan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [nonan(v) for v in o]
    if isinstance(o, np.floating): return nonan(float(o))
    return o


def shown_step(A, k, q, precip_k=None):
    """ECMWF 3-hour timeline (the owner, 29.12.2026): the header, the chart's tag and the centres' values show ONE model step — the one the
    picture is closest to (precipitation: the interval holding the moment) — never an intermediate hour; the picture still moves smoothly"""
    if precip_k is not None: return precip_k
    return min(len(A) - 1, k + (1 if q >= 0.5 else 0))


def tplus(run, t): return int(round((t - run).total_seconds() / 3600))


LCACHE = {}


def step_map(C, k):
    """the map of model step k: the field EXACTLY as the model gives it at that step (no blending with the neighbours, no flow), the
    classes, the relief and the borders — drawn once per step and per worker (the owner, 29.12.2026: a true 3-hour step)"""
    key = (C['fid'], k)
    if key in LCACHE: return LCACHE[key]
    LCACHE.clear()
    v = C['F'][k]; sh = None
    if C['kind'] == 'wind': U, V = C['UV'][k]; v = smooth(np.hypot(U, V))
    if C['kind'] == 'precip':
        if C['SF'] is not None: sh = np.where(np.nan_to_num(v) > 0.02, np.nan_to_num(C['SF'][k]) / np.maximum(np.nan_to_num(v), 1e-6), 0)
        lay = field_layer(C['M'], C['lon'], C['lat'], v, 'precip', C['h'], C['types'][k], sh, C['CL'][k] if C.get('CL') else None)
    else: lay = field_layer(C['M'], C['lon'], C['lat'], v, C['kind'], C['h'])
    m = over(C['base'], lay, False)
    if INSET is not None:   # Asia: the enlarged Central Asia — the same step on its own (cropped) grid
        I = C['inset']; ys, xs = I['sl']; x0, y0, w0, h0 = INSET.rect
        if C['kind'] == 'precip':
            li = field_layer(INSET, C['lon'][xs], C['lat'][ys], v[ys, xs], 'precip', C['h'], tuple(t[ys, xs] for t in C['types'][k]), None if sh is None else sh[ys, xs])
        else: li = field_layer(INSET, C['lon'][xs], C['lat'][ys], v[ys, xs], C['kind'], C['h'])
        m[y0:y0 + h0, x0:x0 + w0] = over(C['base'][y0:y0 + h0, x0:x0 + w0], li[y0:y0 + h0, x0:x0 + w0], False)
    LCACHE[key] = m; return m


FROM8 = {'uz': ['shimoldan', 'shimoli-sharqdan', 'sharqdan', 'janubi-sharqdan', 'janubdan', 'janubi-g‘arbdan', 'g‘arbdan', 'shimoli-g‘arbdan'],
         'ru': ['с севера', 'с северо-востока', 'с востока', 'с юго-востока', 'с юга', 'с юго-запада', 'с запада', 'с северо-запада']}
_COMP = {}


def compass_img(L, north, flow):
    """the compass (the owner, 29.12.2026: the classic eight-point rose, in Uzbek): long N/E/S/W points and shorter NE/SE/SW/NW points,
    each half dark, half light; the rose turned to true north of the map. When the model gives it, the air flow over Uzbekistan at 700 hPa
    (the level that steers clouds and precipitation) as a blue arrow through the centre, «from where» and its speed under the rose."""
    fl_key = None if flow is None else (round(math.degrees(math.atan2(flow[1], flow[0])) / 3), int(((flow[2] + 22.5) % 360) // 45), round(flow[3]))
    key = (L, round(math.degrees(math.atan2(north[1], north[0]))), fl_key)
    if key in _COMP: return _COMP[key]
    import cairocffi as cairo
    import render_arctic as A
    # the owner, 29.12.2026: in the header card (nothing covers the map): the rose 104 px, the flow written to its right
    w_, h_ = 360, 106; S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w_, h_); c = cairo.Context(S); text = _ctx_text(c); cx, cy, R = 53, 53, 40
    nx, ny = north; ex, ey = -ny, nx                                                    # east: north turned 90° clockwise on the screen
    ink = (0.07, 0.09, 0.12)
    def point(dx_, dy_, length, half):
        """one point of the star: a long thin diamond; the left half dark, the right half light (with a dark outline)"""
        px_, py_ = -dy_, dx_; tip = (cx + dx_ * length, cy + dy_ * length)
        l_ = (cx + px_ * half, cy + py_ * half); r_ = (cx - px_ * half, cy - py_ * half)
        c.move_to(cx, cy); c.line_to(*tip); c.line_to(*l_); c.close_path(); c.set_source_rgb(*ink); c.fill()
        c.move_to(cx, cy); c.line_to(*tip); c.line_to(*r_); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*ink); c.set_line_width(0.8); c.stroke()
    r2 = 1 / math.sqrt(2)
    for dx_, dy_ in [((nx + ex) * r2, (ny + ey) * r2), ((ex - nx) * r2, (ey - ny) * r2), ((-nx - ex) * r2, (-ny - ey) * r2), ((nx - ex) * r2, (ny - ey) * r2)]:
        point(dx_, dy_, R * 0.55, 4.5)                                                  # NE, SE, SW, NW
    for dx_, dy_ in [(nx, ny), (ex, ey), (-nx, -ny), (-ex, -ey)]: point(dx_, dy_, R * 0.80, 6.5)   # N, E, S, W
    lab = {'uz': ['Sh', 'Shq', 'J', 'G‘'], 'ru': ['С', 'В', 'Ю', 'З']}[L]
    sub = {'uz': ['ShSh', 'JSh', 'JG‘', 'ShG‘'], 'ru': ['СВ', 'ЮВ', 'ЮЗ', 'СЗ']}[L]
    for i_, (dx_, dy_) in enumerate([(nx, ny), (ex, ey), (-nx, -ny), (-ex, -ey)]):
        rr = R + 4 if i_ % 2 == 0 else R + 2
        text(lab[i_], cx + dx_ * rr, cy + dy_ * rr + 4, 11, (0.72, 0.12, 0.10) if i_ == 0 else ink, True, 'c')
    void_ = sub
    if flow is not None:
        fx, fy, fdeg, sp = flow; n_ = math.hypot(fx, fy) or 1; fx, fy = fx / n_, fy / n_; L0 = R * 0.62
        x0, y0, x1, y1 = cx - fx * L0, cy - fy * L0, cx + fx * L0, cy + fy * L0
        c.move_to(x0, y0); c.line_to(x1 - fx * 8, y1 - fy * 8); c.set_source_rgba(*hexrgb('#1F5FA8'), 0.85); c.set_line_width(3.2); c.set_line_cap(cairo_round()); c.stroke()
        px_, py_ = -fy, fx; c.move_to(x1, y1); c.line_to(x1 - fx * 13 + px_ * 6.5, y1 - fy * 13 + py_ * 6.5); c.line_to(x1 - fx * 13 - px_ * 6.5, y1 - fy * 13 - py_ * 6.5); c.close_path(); c.fill()
        ttl = 'Havo oqimi · 700 gPa' if L == 'uz' else 'Поток воздуха · 700 гПа'
        d_ = FROM8[L][int(((fdeg + 22.5) % 360) // 45)]
        text(ttl, 124, 44, 13, (0.30, 0.38, 0.48), True); text(f"{d_} · {sp:.0f} {'m/s' if L == 'uz' else 'м/с'}", 124, 68, 17, ink, True)
    S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(h_, S.get_stride() // 4, 4)[:, :w_]
    _COMP[key] = np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy(); return _COMP[key]


def render_frame(job):
    """one frame, every language. The owner, 29.12.2026: the frame belongs to ONE model step k — the map, the centres' values, the header,
    the chart's marker and value are those of step k for all its frames, and all change together at the next step; only the wind particles
    keep moving (in the U/V of step k)."""
    import cv2
    k, q, fi = job; C = CTX; n = len(C['F'])
    m = step_map(C, k).copy()
    if C['kind'] == 'wind' and C.get('PT') is not None: draw_particles(m, C['PT'], fi)
    A = C['anchors']; ch = C['chart']; si = k; when = A[k]                 # UTC, the model step
    val = float(ch.ser[k]); kk = k; tt = A[k]; near = k
    x = int(round(ch.x(A[k]))); yv = int(round(ch.y(val)))
    out = []
    for L in C['langs']:
        im = over(m, C['static'][L], True)
        a_, b_ = C['frames'][kk if C['kind'] == 'precip' else near]
        acc = T[L]['acc']((a_ + dt.timedelta(hours=5)).strftime('%H:%M'), (b_ + dt.timedelta(hours=5)).strftime('%H:%M'), C['h']) if C['kind'] == 'precip' else ''
        ipf = C['ip'][kk if C['kind'] == 'precip' else near]
        key = (L, when, acc, C['unc_t'] is not None and tt >= C['unc_t'], ipf)
        if key not in HCACHE: HCACHE[key] = header_img(L, C['kind'], C['per'], C['h'], C['t0'], C['t1'], when, acc, key[3], key[4], C['run'])
        paste(im, HCACHE[key], 0, 0)
        fl = C['flow'][k] if C.get('flow') else None
        paste(im, compass_img(L, C['north'], fl), 1080, 12)   # in the header card, between the time and the period (the owner, 29.12.2026)
        if C['kind'] in ('temp', 'fog', 'wind'):   # the centres' model values (the nearest real step), next to their names
            for ck, (px, py) in C['vpos'][L].items():
                vv = C['cvals'][si].get(ck)
                if vv is not None and not np.isfinite(vv): vv = None   # no value there (outside the data, below the level): no tag
                if vv is not None: tg = pill(cval(vv) if C['kind'] == 'temp' else f"{vv:.0f} {T[L]['ms']}" if C['kind'] == 'wind' else vclass(vv, L), dark=False, size=14 if ck.startswith('ca:') else 17 if TERR == 'uz' else 15, signed=TERR != 'uz' and C['kind'] == 'temp'); paste(im, tg, px, py - tg.shape[0] // 2)
        if C['kind'] == 'precip' and C.get('pvals') is not None:   # the panel's Uzbek centres: the interval's precipitation, mm (0 when dry) — 25.12.2026
            for ck, (px, py) in C['vpos'][L].items():
                vv = C['pvals'][kk].get(ck)
                if vv is not None: tg = pill(mmtxt(vv), dark=False, size=14); paste(im, tg, px, py - tg.shape[0] // 2)
        if TERR != 'uz':   # the world films: the time moving along the line, the time in a tag above it (no chart, no value)
            cv2.line(im, (TX0, TL_Y), (x, TL_Y), (31, 95, 168), 6, cv2.LINE_AA)
            cv2.circle(im, (x, TL_Y), 10, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(im, (x, TL_Y), 7, (20, 35, 58), -1, cv2.LINE_AA)
            tg = pill(f"{when + dt.timedelta(hours=5):%H}:00", dark=True, size=16); px_ = min(max(x - tg.shape[1] // 2, TX0 - 20), TX1 + 20 - tg.shape[1]); paste(im, tg, px_, TL_Y - 16 - tg.shape[0])
            out.append(im); continue
        cv2.line(im, (x, CH_Y0), (x, CH_Y1), (20, 35, 58), 2, cv2.LINE_AA)   # the marker: the same moment as the header and the map
        cv2.circle(im, (x, yv), 7, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(im, (x, yv), 5, (20, 35, 58), -1, cv2.LINE_AA)
        vs = (('+' if round(val, 1) > 0 else '−' if round(val, 1) < 0 else '') + f'{abs(val):.1f}'.replace('.', ',') + ' °C') if C['kind'] == 'temp' else \
             (f'{val:.1f}'.replace('.', ',') + ' ' + T[L]['mm']) if C['kind'] == 'precip' else \
             (f'{val:.0f} %') if C['kind'] == 'fog' else (f'{val:.1f}'.replace('.', ',') + ' ' + T[L]['ms'] + (f" · {T[L]['gustL']} {ch.parts[si]:.0f}" if (ch.parts and np.isfinite(ch.parts[si])) else '')) if C['kind'] == 'wind' else f'{val:.0f} %'
        tg = pill(f"{when + dt.timedelta(hours=5):%H}:00 · {vs}", dark=True, size=16); px_ = min(max(x - tg.shape[1] // 2, TX0), TX1 - tg.shape[1])
        # the world films (the owner, 25.12.2026): the marker's tag never covers the chart's title — over the title it goes just inside the plot
        py_ = CH_Y0 + 4 if (TERR != 'uz' and px_ < CH_TEND.get(L, 0) + 8) else CH_Y0 - tg.shape[0] - 4
        paste(im, tg, px_, py_)
        out.append(im)
    return out


HCACHE = {}
CHECK = []
sys.path.insert(0, str(HERE)); import sound as SOUND   # tools/radar/sound.py, recordings in tools/radar/sounds


def main():
    global NOW, CTX, TRANGE
    import multiprocessing as mp
    ap = argparse.ArgumentParser(); ap.add_argument('npz'); ap.add_argument('out'); ap.add_argument('--layers', default='temp,precip,cloud,fog')
    ap.add_argument('--periods', default='72h,7d,14d'); ap.add_argument('--langs', default='uz,ru'); ap.add_argument('--terr', default='uz')
    ap.add_argument('--no-video', action='store_true', help='only the facts and the texts (video.json), no frames'); ap.add_argument('--workers', type=int, default=os.cpu_count() or 2); ap.add_argument('--now', default='')
    a = ap.parse_args(); langs = a.langs.split(',')
    if a.terr != 'uz':   # world / Europe / Asia: the same engine, another territory
        sys.path.insert(0, str(ROOT / 'tools' / 'world')); import terr as TW; TW.install(globals(), a.terr)
    NOW = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    Dz = np.load(a.npz); res = str(Dz['res']); out = pathlib.Path(a.out) / a.terr; (out / 'check').mkdir(parents=True, exist_ok=True)
    have = set(map(str, Dz['params'])); print('fields:', ' '.join(sorted(have)), flush=True)
    if a.terr != 'uz':   # only the territory's box of the shared global fields
        import profiles as PRF
        b_ = PRF.PROFILES[a.terr]['box']; lo_, la_ = Dz['lon'], Dz['lat']
        xs_ = np.where((lo_ >= b_[0] - 1) & (lo_ <= b_[2] + 1))[0]; ys_ = np.where((la_ >= b_[1] - 1) & (la_ <= b_[3] + 1))[0]
        D2 = {k: Dz[k] for k in Dz.files}
        for k in D2:
            if isinstance(D2[k], np.ndarray) and D2[k].ndim == 3: D2[k] = D2[k][:, ys_[0]:ys_[-1] + 1, xs_[0]:xs_[-1] + 1]
        D2['lon'], D2['lat'] = lo_[xs_[0]:xs_[-1] + 1], la_[ys_[0]:ys_[-1] + 1]; Dz = D2
        th = int(os.environ.get('OSMON_THIN', '1'))   # platform5: a very wide territory (Eurasia) on every th-th grid node, so the film fits a runner's memory
        if th > 1:
            for k in D2:
                if isinstance(D2[k], np.ndarray) and D2[k].ndim == 3: D2[k] = D2[k][:, ::th, ::th]
            D2['lon'], D2['lat'] = D2['lon'][::th], D2['lat'][::th]
    Dz = to_3h(Dz)   # every territory (29.12.2026): the 3-hour slots after 144 h held from the real 6-hourly steps and marked, never interpolated
    if a.terr == 'uz' and os.environ.get('OSMON_LOCAL3') == '1': Dz = to_local3(Dz)   # platform5 demo only
    ENS = np.load(os.environ['OSMON_ENS']) if os.environ.get('OSMON_ENS') and pathlib.Path(os.environ['OSMON_ENS']).exists() and a.terr == 'uz' else None
    M = Map(); base = base_layer(M)
    try: relief = relief_layer(M)
    except Exception as ex: relief = np.zeros((H, W, 4), np.uint8); print('relief not available:', repr(ex)[:120], flush=True)
    ovl = {L: overlay_layer(M, L) for L in langs}; ovl_t = {L: overlay_layer(M, L, want_values=True) for L in langs}
    ovl_p = {L: overlay_layer(M, L, want_values='mm') for L in langs} if (a.terr != 'uz' and INSET is not None and 'precip' in a.layers) else None   # Asia: the panel's Uzbek mm
    steps = list(map(int, Dz['steps'])); UZm = uz_mask(Dz['lon'], Dz['lat'])
    UZall = UZm.copy()
    if a.terr == 'uz':   # the chart and the sound follow Tashkent (the owner, 24.12.2026): the grid cells within 0.12° of the city centre
        LO_, LA_ = np.meshgrid(Dz['lon'], Dz['lat']); UZm = np.hypot((LO_ - 69.2401) * math.cos(math.radians(41.3)), LA_ - 41.2995) <= 0.12
    lon, lat = Dz['lon'], Dz['lat']
    def at(f, lo, la):
        i = np.interp(la, lat, np.arange(len(lat))); j = np.interp(lo, lon, np.arange(len(lon))); i0, j0 = int(i), int(j); di, dj = i - i0, j - j0; q = f[i0:i0 + 2, j0:j0 + 2]
        return float(q[0, 0] * (1 - di) * (1 - dj) + q[0, 1] * (1 - di) * dj + q[1, 0] * di * (1 - dj) + q[1, 1] * di * dj)
    inset_ctx = None
    UZK = {k_ for k_, *_ in (UZ_CENTRES if 'UZ_CENTRES' in globals() else CENTRES)}
    if INSET is not None:
        import profiles as PRF
        b_ = PRF.PROFILES['ca']['box']; xs_ = np.where((lon >= b_[0]) & (lon <= b_[2]))[0]; ys_ = np.where((lat >= b_[1]) & (lat <= b_[3]))[0]
        inset_ctx = dict(sl=(slice(ys_[0], ys_[-1] + 1), slice(xs_[0], xs_[-1] + 1)))
    for kind in a.layers.split(','):
        global WLEVEL
        fk = kind; WLEVEL = None
        if kind.startswith('wind') and kind != 'wind': WLEVEL = int(kind[4:]); kind = 'wind'   # wind850, wind500, wind250: the upper levels
        for per in (['48h'] if kind == 'fog' else a.periods.split(',')):   # fog and visibility: 48 hours (the owner, 24.12.2026), 3-hourly
            t_from = os.environ.get('OSMON_FROM')   # the daily voiced film: the window starts at this UTC moment (e.g. tomorrow 02:00 Tashkent)
            run, h, ends = build_steps(Dz, per, dt.datetime.fromisoformat(t_from.replace('Z', '')) - dt.timedelta(minutes=1) if t_from else NOW, kind); n = len(ends)
            if n < PER[per]['n'] + (1 if kind != 'precip' else 0): print('WARNING', kind, per, 'only', n, 'steps', flush=True)
            F, TY, SF, UV = [], [], [], []
            for s in ends:
                i, j = steps.index(s), steps.index(s - h)
                if kind == 'precip' and (s - h) in INTERP and (s - 2 * h) in steps: j = steps.index(s - 2 * h)   # the real 6-hour total, shown as such
                if kind == 'precip' and s in INTERP and F:   # a slot without a model step: the previous REAL interval held (no empty map → no blink, 29.12.2026)
                    F.append(F[-1]); TY.append(TY[-1])
                    if 'sf' in have: SF.append(SF[-1])
                    continue
                if kind == 'precip':
                    v = (Dz['tp'][i] - Dz['tp'][j]) * 1000.0; v[v < 0] = 0
                    conv = np.zeros(v.shape, bool)
                    if 'cp' in have and 'mucape' in have:
                        c = (Dz['cp'][i] - Dz['cp'][j]) * 1000.0; conv = (c >= 0.5 * np.maximum(v, 1e-6)) & (np.nan_to_num(Dz['mucape'][i]) >= 300) & (v >= 1)
                    F.append(smooth(v)); TY.append((Dz['ptype'][i], conv))
                    if 'sf' in have: sw = (Dz['sf'][i] - Dz['sf'][j]) * 1000.0; sw[sw < 0] = 0; SF.append(smooth(np.minimum(sw, v)))
                elif kind == 'temp': F.append(smooth(Dz['2t'][i] - 273.15))
                elif kind == 'fog': F.append(fsl_vis(Dz, i))
                elif kind == 'wind':
                    if WLEVEL:   # a pressure level: its own u, v; below the ground (surface pressure under the level) left empty
                        u_, v_ = Dz[f'u@{WLEVEL}'][i].astype(np.float32), Dz[f'v@{WLEVEL}'][i].astype(np.float32)
                        if 'sp' in (Dz.files if hasattr(Dz, 'files') else Dz): bg = np.nan_to_num(Dz['sp'][i], nan=1e6) < WLEVEL * 100; u_, v_ = np.where(bg, np.nan, u_), np.where(bg, np.nan, v_)
                    else: u_, v_ = Dz['10u'][i].astype(np.float32), Dz['10v'][i].astype(np.float32)
                    F.append(smooth(np.hypot(u_, v_))); UV.append((u_, v_))
                else: F.append(smooth(Dz['tcc'][i]))
            FL = []   # no optical flow: the fields are never moved or blended between steps (the owner, 29.12.2026)
            frames = [(run + dt.timedelta(hours=s - (2 * h if ((s - h) in INTERP and s not in INTERP) else h)), run + dt.timedelta(hours=s)) for s in ends] if kind == 'precip' else \
                     [(run + dt.timedelta(hours=s), run + dt.timedelta(hours=s)) for s in ends]
            t0, t1 = (frames[0][0], frames[-1][1]) if kind == 'precip' else (frames[0][1], frames[-1][1])
            unc_t = t0 + dt.timedelta(days=7) if per == '14d' else None
            # the chart's series: the mean over Uzbekistan; precipitation split by the snow share (rain < 30 %, wet snow 30–70 %, snow ≥ 70 %)
            WG = np.broadcast_to(np.cos(np.radians(lat))[:, None], UZm.shape)[UZm]                    # cell areas: cos(latitude)
            wm = lambda x: float(np.nansum(x * WG) / max(1e-9, np.sum(WG * np.isfinite(x))))
            ser = [wm(f[UZm]) for f in F]; parts = None
            if kind == 'fog':   # the share (%) of Uzbekistan's area in each class under 5 km
                M_ = UZall; WA = np.broadcast_to(np.cos(np.radians(lat))[:, None], M_.shape)[M_]
                parts = [[float(100 * np.sum(WA * ((np.nan_to_num(f[M_], nan=99) >= VLEV[c_]) & (np.nan_to_num(f[M_], nan=99) < VLEV[c_ + 1]))) / WA.sum()) for c_ in range(5)] for f in F]
                ser = [sum(p_) for p_ in parts]
            if kind == 'precip':
                parts = []
                for k, f in enumerate(F):
                    r = np.where(f > 0.02, (SF[k] if SF else 0 * f) / np.maximum(f, 1e-6), 0); ff = np.nan_to_num(f)
                    parts.append([wm(np.where(r < 0.3, ff, 0)[UZm]), wm(np.where((r >= 0.3) & (r < 0.7), ff, 0)[UZm]), wm(np.where(r >= 0.7, ff, 0)[UZm])])
                ser = [sum(p_) for p_ in parts]
            if kind == 'temp':
                lo_ = 2 * math.floor(min(np.nanmin(f) for f in F) / 2) - 2; hi_ = 2 * math.ceil(max(np.nanmax(f) for f in F) / 2) + 2
                TRANGE = TEMP_RANGE   # one fixed scale per product (the owner, 24.12.2026)
            ens = ens_series(ENS, run, kind, frames) if per == '14d' else None
            if per == '14d': print('ensemble', kind, 'used' if ens else 'not used (no file, another run or < 40 members)', ens['n'] if ens else '', flush=True)
            if kind == 'wind':   # Tashkent: the mean wind (from U/V) and the model's own gust field (10fg), never a multiple of the mean
                ser = [math.hypot(wm(u_[UZm]), wm(v_[UZm])) if False else wm(np.hypot(u_, v_)[UZm]) for u_, v_ in UV]
                parts = [(wm(Dz['10fg'][steps.index(s_)][UZm]) if np.isfinite(Dz['10fg'][steps.index(s_)][UZm]).any() else float('nan')) for s_ in ends] if ('10fg' in have and '10fg' in (Dz.files if hasattr(Dz, 'files') else Dz) and not WLEVEL) else None
                if parts is not None and not np.isfinite(parts).any(): parts = None
                print('gusts', 'from 10fg' if parts else 'not in the data — not shown', flush=True)
            chart = Chart(kind, frames, t0, t1, ser, parts, unc_t, ens)
            # the text under the film, from the same data (tools/radar/texts.py): the facts, the caption, its check
            try:
                import texts as TXT
                PTS = list(CENTRES) + ([(k_, lo_, la_) for k_, lo_, la_ in TXT.MOUNT] if (a.terr == 'uz' and kind != 'fog') else [])   # + the mountain points (Tog‘li hududlar)
                cen = [{p_[0]: at(f, p_[1], p_[2]) for p_ in PTS} for f in F]
                csn = [{p_[0]: at(f, p_[1], p_[2]) for p_ in PTS} for f in SF] if (kind == 'precip' and SF) else None
                regs = None
                if a.terr in TXT.REGIONS:
                    LOg, LAg = np.meshgrid(lon, lat); Wg = np.cos(np.radians(LAg)); regs = {}
                    for rk, (x0, y0, x1, y1) in TXT.REGIONS[a.terr].items():
                        mk = UZall & (LOg >= x0) & (LOg <= x1) & (LAg >= y0) & (LAg <= y1)
                        if mk.sum() > 20: regs[rk] = [float(np.nansum(f[mk] * Wg[mk]) / np.sum(Wg[mk])) for f in F]
                nmz = {ck: (uz, ru) for ck, lo, la, uz, ru, *_ in CENTRES}
                # Osmon Editorial Engine (tools/radar/editorial.py, approved by the owner 25.12.2026): the facts, the caption, its quality control
                import editorial as ED
                INP = dict(kind=kind, per=per, terr=a.terr, times=[f'{b_:%Y-%m-%dT%H:%MZ}' for _, b_ in frames], cen=cen, csn=csn, ser=[float(v) for v in ser] if ser is not None else None,
                           regs=regs, names=nmz, run=f'{run:%Y-%m-%dT%H:%MZ}', res=res, unc=f'{unc_t:%Y-%m-%dT%H:%MZ}' if unc_t else None)
                if os.environ.get('OSMON_TEXT_INPUTS'):   # the demo: the analysis inputs kept, so the writing can be reviewed without a rebuild
                    import json as _jj; _jj.dump(INP, open(out / f'text_inputs_{kind}_{per}.json', 'w'), ensure_ascii=False)
                FACTS = ED.facts(INP) if kind != 'wind' else None
                CAP, PROB = (ED.compose(FACTS), None) if kind != 'wind' else (None, [])
                if kind != 'wind': PROB = ED.check(FACTS, CAP)
                if kind == 'wind':   # the wind film's own text (the editorial engine has no wind rules yet)
                    CAPS = {L_: wind_caption(L_, a.terr, per, cen, INP['times'], {k_: list(v_) for k_, v_ in nmz.items()}, res) for L_ in ('uz', 'ru')}; PROBS = {L_: [] for L_ in CAPS}
                    CAP = CAPS['uz'] + '\n\n' + CAPS['ru']; PROB = []; FACTS = dict(kind='wind', per=per, terr=a.terr)
                else:
                    CAPS = {L_: ED.compose_one(FACTS, L_) for L_ in ('uz', 'ru')}; PROBS = {L_: ED.check(FACTS, c_) for L_, c_ in CAPS.items()}   # the bot: one language per user
            except Exception as ex:
                import traceback; traceback.print_exc(); FACTS, CAP, PROB = None, None, ['text failed: ' + repr(ex)[:160]]; CAPS, PROBS = {}, {}
            if ens is not None and CAPS:   # the ensemble's line under the 14-day film (the text checks above stay on the model text)
                for L_ in list(CAPS):
                    if kind == 'temp':
                        k7 = min(range(len(frames)), key=lambda i: abs((frames[i][1] - t0).total_seconds() - 10 * 86400))
                        sg = lambda v: ('+' if round(v) > 0 else '−' if round(v) < 0 else '') + f'{abs(round(v))}°'
                        line = ENSL[L_]['cap_t'].format(n=ens['n'], d=10, lo=sg(ens['p10'][k7]), hi=sg(ens['p90'][k7]))
                    elif kind == 'precip':
                        line = ENSL[L_]['cap_p'].format(n=ens['n'], k=ens['wet'] + 0, pc=round(100 * ens['wet'] / max(1, ens['n'])))
                    else: continue
                    c_ = CAPS[L_]
                    if isinstance(c_, str):
                        n_ = c_.replace('\n\n' + ED.FOOT, '\n\n🎲 ' + line + '\n\n' + ED.FOOT) if ('\n\n' + ED.FOOT) in c_ else c_.rstrip() + '\n\n🎲 ' + line
                        if ED.tglen(n_) <= 1024: CAPS[L_] = n_
            print('text', kind, per, 'problems:', PROB, flush=True)
            if a.no_video:
                CHECK.append(dict(kind=kind, per=per, steps=n, run=f'{run:%Y-%m-%dT%H:%MZ}', res=res, first=f'{frames[0][1]:%Y-%m-%dT%H:%MZ}', last=f'{frames[-1][1]:%Y-%m-%dT%H:%MZ}',
                                  facts=FACTS, caption=CAP, text_problems=PROB, captions=CAPS, captions_problems=PROBS)); continue
            static = {}
            for L in langs:
                ov = ovl_t[L][0] if kind in ('temp', 'fog', 'wind') else ovl_p[L][0] if (kind == 'precip' and ovl_p) else ovl[L]
                static[L] = merge([(relief, False), (ov, False), (footer_img(L, kind, per, h, run, res, chart, TRANGE if kind == 'temp' else None), True)])
            cvals = [{ck: at(f, lo, la) for ck, lo, la, *_ in CENTRES} for f in F] if kind in ('temp', 'fog', 'wind') else None
            cuv = [{ck: (at(u_, lo, la), at(v_, lo, la)) for ck, lo, la, *_ in CENTRES} for u_, v_ in UV] if kind == 'wind' else None
            CL = [Dz['tcc'][steps.index(s_)] for s_ in ends] if (kind == 'precip' and 'tcc' in have) else None
            # the compass: true north at Uzbekistan's centre on this map, and the 700 hPa flow over Uzbekistan (area mean of U and V) at each step
            c0 = np.array(M.px(64.5, 41.5), float); c1 = np.array(M.px(64.5, 42.5), float); nv = c1 - c0; north = tuple(nv / (np.linalg.norm(nv) or 1))
            flow = None
            if 'u@700' in Dz and 'v@700' in Dz and UZall.any():
                WA_ = np.broadcast_to(np.cos(np.radians(lat))[:, None], UZall.shape)[UZall]; flow = []
                for s_ in ends:
                    i_ = steps.index(s_); uu, vv = Dz['u@700'][i_][UZall], Dz['v@700'][i_][UZall]; ok_ = np.isfinite(uu) & np.isfinite(vv)
                    if not ok_.any(): flow.append(None); continue
                    um, vm = float(np.sum(uu[ok_] * WA_[ok_]) / WA_[ok_].sum()), float(np.sum(vv[ok_] * WA_[ok_]) / WA_[ok_].sum())
                    p1 = np.array(M.px(64.5 + um * 0.02 / math.cos(math.radians(41.5)), 41.5 + vm * 0.02), float) - c0
                    flow.append((float(p1[0]), float(p1[1]), (math.degrees(math.atan2(-um, -vm)) + 360) % 360, math.hypot(um, vm)))
            print('compass flow 700 hPa:', 'from the model' if flow else 'not in the data — rose only', flush=True)
            CTX = dict(north=north, flow=flow, CL=CL, run=run, cuv=cuv, UV=UV or None, hold=PER[per]['hold'] if not PER[per].get('full') else 30.0 / max(1, n - 1), SF=SF if SF else None, F=F, FL=FL, types=TY, kind=kind, h=h, M=M, lon=lon, lat=lat, base=base, static=static, langs=langs, per=per,
                       frames=frames, t0=t0, t1=t1, unc_t=unc_t, chart=chart, anchors=[b for _, b in frames],
                       vpos={L: (ovl_p[L][1] if (kind == 'precip' and ovl_p) else ovl_t[L][1]) for L in langs}, cvals=cvals,
                       pvals=[{ck: at(f, lo, la) for ck, lo, la, *_ in CENTRES if ck.startswith('ca:') and ck[3:] in UZK} for f in F] if (kind == 'precip' and ovl_p) else None, inset=inset_ctx, ip=[s_ in INTERP for s_ in ends])
            HCACHE.clear()
            hold = PER[per]['hold'] if not PER[per].get('full') else 30.0 / max(1, n - 1)
            fps_s = max(8, int(round(hold * FPS))); nf = n * fps_s + FPS; total = nf / FPS   # every step the same number of frames, the last held 1 s more
            jobs = [(min(n - 1, f // fps_s), 0.0, f) for f in range(nf)]
            CTX['fid'] = f'{fk}_{per}'
            if kind == 'wind': CTX['PT'] = particles(CTX, jobs)   # Wind Engine 7.0: one continuous particle system along the master timeline
            # the weather sound (the owner, 24.12.2026): rain, wet snow / snow, thunder and wind in Tashkent (Uzbekistan films) at each real step, the same
            # for both languages; between the steps the levels glide like the picture
            # each film its own sound (the owner, 24.12.2026): precipitation — rain / snow / thunder / wind; temperature — frost at −5 °C and below,
            # warm air at +5 °C and above (Tashkent or the territory's mean); cloud — the soft air of the clouds
            if kind == 'precip': snd, smode = weather_levels(Dz, steps, ends, h, UZm, have, point=a.terr == 'uz'), 'radar'
            elif kind == 'temp': snd, smode = [dict(frost=0.0 if v > -5 else float(min(1.0, 0.45 + (-5 - v) / 18)), warm=0.0 if v < 5 else float(min(1.0, 0.45 + (v - 5) / 20))) for v in ser], 'tempfx'
            elif kind == 'fog': snd, smode = [dict(cloud=float(np.clip(v / 40.0, 0, 1)), wind=0.05) for v in ser], 'cloudfx'   # fog: soft muffled air, fuller as the fog spreads   # fog: a soft, muffled air
            elif kind == 'wind': snd, smode = [dict(cloud=0.1, wind=float(np.clip(v / 12.0, 0.1, 1))) for v in ser], 'cloudfx'   # wind: the air louder as the wind grows
            else: snd, smode = [dict(cloud=float(np.clip(v / 100.0, 0, 1)), wind=0.15) for v in ser], 'cloudfx'
            levels = [{key: (snd[k][key] * (1 - q) + snd[min(k + 1, n - 1)][key] * q) if key != 'snow' else snd[k if q < 0.5 else min(k + 1, n - 1)][key]
                       for key in snd[k]} for k, q, _ in jobs]
            wav = out / f'{fk}_{per}.wav'; SOUND.track(levels, 1 / FPS, wav, seed=hash((kind, per)) % 1000, mode=smode)
            procs = {L: subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                                          '-c:v', 'libx264', '-preset', 'medium', '-tune', 'animation', '-crf', '25', '-g', '60', '-maxrate', f'{int(16.5e6 * 8 / total)}', '-bufsize', f'{int(16.5e6 * 8 / total * 2)}',
                                          '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out / f'{fk}_{per}_{L}.part.mp4')], stdin=subprocess.PIPE) for L in langs}
            checks = {0, nf // 4, nf // 2, (3 * nf) // 4, nf - 1}
            with mp.get_context('fork').Pool(a.workers) as pool:
                for f, imgs in enumerate(pool.imap(render_frame, jobs, chunksize=4)):
                    for L, im in zip(langs, imgs):
                        procs[L].stdin.write(im.tobytes())
                        if f in checks:
                            import PIL.Image as I; I.fromarray(im).save(out / 'check' / f'{fk}_{per}_{L}_{f:04d}.png')
            for L in langs:
                procs[L].stdin.close()
                if procs[L].wait() != 0: raise RuntimeError('ffmpeg failed')
                os.replace(out / f'{fk}_{per}_{L}.part.mp4', out / f'{fk}_{per}_{L}.mp4')
                SOUND.mux(out / f'{fk}_{per}_{L}.mp4', wav, keep=True, tag=f'osmon;terr={TERR};kind={kind};per={per};lang={L};run={run:%Y-%m-%dT%H:%MZ}')
            wav.unlink()
            for L in langs:   # Telegram takes a video by URL only under 20 MB: a heavier film is encoded once more, a little stronger
                f_ = out / f'{fk}_{per}_{L}.mp4'; crf = 25
                while f_.stat().st_size > 19.0e6 and crf < 33:
                    crf += 2; tmp = f_.with_name(f_.stem + '.tmp.mp4')
                    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(f_), '-c:v', 'libx264', '-preset', 'medium', '-tune', 'animation', '-crf', str(crf), '-g', '60', '-c:a', 'copy',
                                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], check=True); tmp.replace(f_)
                    print('re-encoded', f_.name, 'crf', crf, f'{f_.stat().st_size / 1e6:.1f} MB', flush=True)
            gaps = [(frames[i + 1][1] - frames[i][1]).total_seconds() / 3600 for i in range(n - 1)]
            # the frame report (the owner, 29.12.2026): frame, model step, valid time, T+, model or held slot, source, run, field id
            import hashlib, csv as _csv
            fids = [hashlib.sha1(np.nan_to_num(F[k_]).astype(np.float32).tobytes()).hexdigest()[:12] for k_ in range(n)]
            with open(out / f'{fk}_{per}_frames.csv', 'w', newline='') as fh:
                wr = _csv.writer(fh); wr.writerow(['frame', 'step_index', 'tashkent_utc5', 'valid_utc', 'header_utc', 'chart_utc', 'T_plus', 'slot', 'interval_utc', 'model', 'run_utc', 'field_id'])
                for k_, _q, f_ in jobs:
                    a_, b_ = frames[k_]; s_ = ends[k_]
                    wr.writerow([f_, k_, f'{b_ + dt.timedelta(hours=5):%Y-%m-%d %H:%M}', f'{b_:%Y-%m-%dT%H:%MZ}', f'{b_:%Y-%m-%dT%H:%MZ}', f'{chart.frames[k_][1]:%Y-%m-%dT%H:%MZ}', s_, 'held (no model step)' if s_ in INTERP else 'model',
                                 f'{a_:%H:%M}-{b_:%H:%M}' if kind == 'precip' else '', f"ECMWF IFS {'0.1' if res == '0p1' else '0.25'}" + (f' {WLEVEL} hPa' if WLEVEL else ''), f'{run:%Y-%m-%dT%H:%MZ}', fids[k_]])
            try: SUM = summary(kind, frames, F, [{ck: at(f, lo, la) for ck, lo, la, *_ in CENTRES} for f in F], ser, parts)
            except Exception as ex: SUM = dict(error=repr(ex)[:200]); print('summary failed:', SUM, flush=True)
            CHECK.append(dict(sum=SUM, facts=FACTS, caption=CAP, text_problems=PROB, captions=CAPS, captions_problems=PROBS, kind=fk, per=per, steps=n, interpolated=sum(1 for e in ends if e in INTERP), want=PER[per]['n'] + (1 if kind != 'precip' else 0), step_h=h, gaps_ok=all(abs(g - h) < 1e-6 for g in gaps), held=[e for e in ends if e in INTERP],
                              acc_ok=kind != 'precip' or all((b_ - a_).total_seconds() in (h * 3600, 2 * h * 3600) for a_, b_ in frames),   # a 6-hour total after a held slot
                              first=f'{frames[0][1]:%Y-%m-%dT%H:%MZ}', last=f'{frames[-1][1]:%Y-%m-%dT%H:%MZ}', hours=round((t1 - t0).total_seconds() / 3600),
                              seconds=round(total, 1), frames=nf, run=f'{run:%Y-%m-%dT%H:%MZ}', res=res,
                              missing_steps=[x for x in sorted(set(ends) | (set(e - h for e in ends) if kind == 'precip' else set())) if x not in INTERP and not np.isfinite(Dz[{'precip': 'tp', 'temp': '2t', 'wind': '10u', 'cloud': 'tcc', 'fog': '2d'}[kind]][steps.index(x)]).any() and x > 0],
                              grid_deg=round(float(abs(lat[1] - lat[0])), 3), mb={L: round(os.path.getsize(out / f'{fk}_{per}_{L}.mp4') / 1e6, 1) for L in langs}))
            print('video', kind, per, n, 'real steps,', nf, 'frames,', f'{total:.1f} s', CHECK[-1]['mb'], flush=True)
    import json as _j
    _j.dump(nonan(dict(run=CHECK[0]['run'] if CHECK else None, res=res, source=str(Dz['source']) if 'source' in Dz else 'https://data.ecmwf.int/forecasts', made=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), films=CHECK)),
            open(out / 'video.json', 'w'), ensure_ascii=False, indent=1, allow_nan=False)


NOW = None
if __name__ == '__main__':
    main()
