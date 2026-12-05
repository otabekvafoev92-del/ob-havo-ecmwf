"""The 15-day forecast video of a place: the SAME template as the «Осадки» video (tools/video_template.py + video_config.py): 1920×1080, 30 FPS, H.264, ~22 s.
Scenes: intro 1.5 s → the 15 days, one after another (card of the day, temperature chart, strip of all days, confidence timeline) → the main conclusion → the end card 2 s.
Day 1–5: high confidence, 6–10: medium, 11–15: preliminary. All sizes, colours, times are in tools/video_config.py: change them there and every video follows.
Data: Open-Meteo (ECMWF IFS 0.25°, the chance of precipitation from the best-match model), the place's own time zone. Nothing is invented: a missing value is shown as «—».
The place is the CONFIRMED one that the bot passes in (--lat/--lon/--name): before drawing, the data is checked to be of that place and of the right days; otherwise nothing is built.
Usage: python tools/days15_video.py out_dir --lat 41.31 --lon 69.28 --name Ташкент --lang ru [--fixture f.json] [--frames 0,60,300]   (writes d15.mp4 and d15.json)"""
import sys, os, json, math, argparse, subprocess, shutil, datetime as dt
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_config as VC
import video_template as VT
from video_config import BRAND_COLORS as BC, VIDEO_FPS as FPS

DAYS = 15
INTRO_SEC, DAY_SEC, SUMMARY_SEC, END_SEC = 1.5, 1.0, 4.0, 2.0
def confidence(n): return 'high' if n <= 5 else 'mid' if n <= 10 else 'prelim'

# ---------- words ----------
TX = {
    'ru': dict(title='15 дней', place_sub='Прогноз погоды на 15 дней', wd=['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], wds=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'],
               mon=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], mons=['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'],
               day='Днём', night='Ночью', rain='Осадки', wind='Ветер', gust='порывы', ms='м/с', mm='мм', kind=dict(clear='ясно', part='переменная облачность', cloud='облачно', rain='дождь', snow='снег', storm='гроза', fog='туман'),
               conf=dict(high='Высокая уверенность', mid='Средняя уверенность', prelim='Предварительный прогноз'), note='Чем дальше срок прогноза, тем выше вероятность его изменения.',
               concl='Главный вывод на 15 дней', warmer='Ожидается потепление', colder='Ожидается похолодание', steady='Температура меняется слабо', dry='Существенных осадков не ожидается', wet='Осадки вероятны', warmest='Самый тёплый день', coldest='Самый холодный день',
               windy='Возможен сильный ветер', calm='Сильного ветра не ожидается', models='Модель: ECMWF IFS. Сравнение с другими моделями пока недоступно.', end2='Прогноз обновляется по мере поступления новых данных.', none='—', local='Местное время'),
    'uz': dict(title='15 kun', place_sub='15 kunlik ob-havo prognozi', wd=['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], wds=['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'],
               mon=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], mons=['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'],
               day='Kunduzi', night='Kechasi', rain='Yog‘in', wind='Shamol', gust='zarbalar', ms='m/s', mm='mm', kind=dict(clear='ochiq osmon', part='o‘zgaruvchan bulutli', cloud='bulutli', rain='yomg‘ir', snow='qor', storm='momaqaldiroq', fog='tuman'),
               conf=dict(high='Yuqori ishonchlilik', mid='O‘rtacha ishonchlilik', prelim='Dastlabki prognoz'), note='Muddat qancha uzoq bo‘lsa, prognoz o‘zgarishi ehtimoli shuncha yuqori.',
               concl='15 kunlik asosiy xulosa', warmer='Iliydi', colder='Sovuydi', steady='Harorat kam o‘zgaradi', dry='Sezilarli yog‘in kutilmaydi', wet='Yog‘in ehtimoli bor', warmest='Eng iliq kun', coldest='Eng sovuq kun',
               windy='Kuchli shamol bo‘lishi mumkin', calm='Kuchli shamol kutilmaydi', models='Model: ECMWF IFS. Boshqa modellar bilan taqqoslash hozircha mavjud emas.', end2='Prognoz yangi ma’lumotlar kelishi bilan yangilanib turadi.', none='—', local='Mahalliy vaqt'),
}
TX['ru'].update(title_v='Прогноз на 15 дней', tz_tash='по Ташкенту', dayn='день {i} из {n}', span='дни {a}–{b}', legend='УВЕРЕННОСТЬ', temp_l='🌡 °C', pop_l='осадки, %', gust_l='порывы, м/с',
                models='Модель: ECMWF IFS · обновлено {u}', note='Чем дальше срок прогноза, тем выше вероятность его изменения')
TX['uz'].update(title_v='15 kunlik prognoz', tz_tash='Toshkent vaqti', dayn='{i}-kun / {n}', span='{a}–{b}-kunlar', legend='ISHONCHLILIK', temp_l='°C', pop_l='yog‘in, %', gust_l='zarbalar, m/s',
                models='Model: ECMWF IFS · yangilandi {u}', note='Muddat qancha uzoq bo‘lsa, prognoz o‘zgarishi ehtimoli shuncha yuqori')
for _l in TX: TX[_l]['temp_l'] = TX[_l]['temp_l'].replace('🌡 ', '') + ' (' + ('день / ночь' if _l == 'ru' else 'kun / tun') + ')'

WMO = {0: 'clear', 1: 'part', 2: 'part', 3: 'cloud', 45: 'fog', 48: 'fog'}
def kind_of(code):
    c = int(code or 0)
    return WMO.get(c) or ('storm' if c >= 95 else 'snow' if 71 <= c <= 77 or c in (85, 86) else 'rain' if 51 <= c <= 67 or 80 <= c <= 82 else 'cloud')

def fT(v, dash='—'):
    if v is None or (isinstance(v, float) and math.isnan(v)): return dash
    r = round(v); return ('+' if r > 0 else '−' if r < 0 else '') + str(abs(r))
def fmm(v): return f'{round(v * 10) / 10:g}'.replace('.', ',')
def lerp(a, b, t): return a + (b - a) * t
def mixc(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))

# ---------- data ----------
def fetch(lat, lon):
    import requests
    base = dict(latitude=f'{lat:.3f}', longitude=f'{lon:.3f}', timezone='auto', forecast_days=16, wind_speed_unit='ms')
    dd = 'temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code,wind_speed_10m_max,wind_gusts_10m_max,wind_direction_10m_dominant'
    r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(base, daily=dd, models='ecmwf_ifs025'), timeout=60); r.raise_for_status(); A = r.json()
    try:
        b = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(base, daily='precipitation_probability_max'), timeout=60); b.raise_for_status()
        A['daily']['precipitation_probability_max'] = b.json()['daily'].get('precipitation_probability_max')
    except Exception as e: print('no chance of precipitation', e, flush=True)
    return A

def prepare(J, lat, lon, now=None):
    """The 15 days from the local today, checked: the data is of the place that was asked for and starts on the right day. Raises ValueError otherwise."""
    d = J.get('daily') or {}; T = d.get('time') or []
    if not T: raise ValueError('no daily data')
    if J.get('latitude') is not None and J.get('longitude') is not None and (abs(J['latitude'] - lat) > 0.6 or abs(J['longitude'] - lon) > 0.8):
        raise ValueError(f"the data is for {J['latitude']},{J['longitude']}, not for the chosen place {lat},{lon}")
    off = J.get('utc_offset_seconds', 0); now = now or dt.datetime.utcnow(); today = (now + dt.timedelta(seconds=off)).date()
    start = next((i for i, t in enumerate(T) if dt.date.fromisoformat(t) >= today), None)
    if start is None or (dt.date.fromisoformat(T[start]) - today).days > 1: raise ValueError('the forecast does not start today')
    g = lambda k, i: ((d.get(k) or [None] * len(T))[i])
    days = []
    for n in range(DAYS):
        i = start + n
        if i >= len(T): break
        wsp, gst = g('wind_speed_10m_max', i), g('wind_gusts_10m_max', i)
        days.append(dict(date=T[i], no=n + 1, tmax=g('temperature_2m_max', i), tmin=g('temperature_2m_min', i), kind=kind_of(g('weather_code', i)), pop=g('precipitation_probability_max', i), mm=g('precipitation_sum', i),
                         wind=wsp, gust=gst, dir=g('wind_direction_10m_dominant', i), conf=confidence(n + 1)))
    if len(days) < DAYS: raise ValueError(f'only {len(days)} days of {DAYS}')
    for a, b in zip(days, days[1:]):
        if (dt.date.fromisoformat(b['date']) - dt.date.fromisoformat(a['date'])).days != 1: raise ValueError('the days are not in order')
    if sum(1 for x in days if x['tmax'] is None or x['tmin'] is None) > 3: raise ValueError('too many days without temperature')
    return days, J.get('timezone') or 'auto'

def summarize(days):
    tm = [x for x in days if x['tmax'] is not None]
    wet = [x for x in days if (x['pop'] or 0) >= 40 or (x['mm'] or 0) >= 1]
    warm = max(tm, key=lambda x: x['tmax']) if tm else None; cold = min([x for x in days if x['tmin'] is not None], key=lambda x: x['tmin'], default=None)
    first = [x['tmax'] for x in tm[:5]]; last = [x['tmax'] for x in tm[-5:]]
    delta = (sum(last) / len(last) - sum(first) / len(first)) if first and last else 0
    gmax = max([x['gust'] for x in days if x['gust'] is not None] or [0])
    tmin_all = min([x['tmin'] for x in days if x['tmin'] is not None] or [0]); tmax_all = max([x['tmax'] for x in days if x['tmax'] is not None] or [0])
    return dict(trend='warmer' if delta >= 2 else 'colder' if delta <= -2 else 'steady', wet=[x['date'] for x in wet], warm=warm and dict(date=warm['date'], t=warm['tmax']), cold=cold and dict(date=cold['date'], t=cold['tmin']),
                gust_max=gmax, windy=gmax >= 15, tmin_all=tmin_all, tmax_all=tmax_all)

def dparts(iso):
    d = dt.date.fromisoformat(iso); return d, d.weekday()


# ---------- drawing (matplotlib, on the common template) ----------
_ic = None
def icon_arr(kind):
    global _ic
    if _ic is None:
        import city72_video as c72; _ic = c72.icon
    return np.asarray(_ic(kind, False, 160))

CONF_COL = {'high': '#2a9d57', 'mid': '#d99a1a', 'prelim': '#d9604c'}
def tz_label(tz, X): return X['tz_tash'] if tz == VC.TZ else X['local']
def wdate(iso, X): d = dt.date.fromisoformat(iso); return f"{X['wds'][d.weekday()]} {d.day:02d}.{d.month:02d}"
def tt(v): return (fT(v) + '°') if v is not None else '—'

def icon_at(fig, cx, cy, px, kind, alpha=1.0, z=5):
    ax = fig.add_axes([cx - px / 2 / VT.W, cy - px / 2 / VT.H, px / VT.W, px / VT.H]); ax.axis('off'); ax.set_zorder(z); ax.imshow(icon_arr(kind), alpha=alpha); return ax

def panel(fig, x, y, w, h, fc='#f1f3f5', ec='none', lw=1, z=1, alpha=1.0):
    fig.add_artist(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.012', transform=fig.transFigure, fc=fc, ec=ec, lw=lw, zorder=z, alpha=alpha, mutation_aspect=VT.W / VT.H))

DET = (0.016, 0.50, 0.46, 0.38)   # card of the day: x, y, w, h  (inside the work area, as the map is in the «Осадки» frame)
def detail(fig, day, X, a=1.0):
    if a <= 0.01: return
    x, y, w, h = DET; ink, mu = BC['ink'], BC['muted']; d = dt.date.fromisoformat(day['date'])
    fig.text(x + 0.016, y + h - 0.05, f"{X['wd'][d.weekday()].capitalize()}, {d.day} {X['mon'][d.month - 1]}", fontsize=30, fontweight='bold', color=ink, va='center', alpha=a, zorder=6)
    cc = CONF_COL[day['conf']]; ct = X['conf'][day['conf']]
    fig.text(x + 0.016, y + h - 0.105, '●  ' + ct, fontsize=17, fontweight='bold', color=cc, va='center', alpha=a, zorder=6)
    icon_at(fig, x + 0.075, y + 0.165, 190, day['kind'], a)
    fig.text(x + 0.075, y + 0.058, X['kind'].get(day['kind'], ''), fontsize=17, fontweight='semibold', color=ink, ha='center', va='center', alpha=a, zorder=6)
    fig.text(x + w - 0.016, y + h - 0.16, X['day'], fontsize=16, color=mu, ha='right', va='center', alpha=a, zorder=6)
    fig.text(x + w - 0.016, y + h - 0.225, tt(day['tmax']), fontsize=60, fontweight='bold', color=BC['temp'], ha='right', va='center', alpha=a, zorder=6)
    fig.text(x + w - 0.016, y + 0.045, tt(day['tmin']), fontsize=34, fontweight='bold', color=BC['night'], ha='right', va='center', alpha=a, zorder=6)
    fig.text(x + w - 0.016 - 0.075, y + 0.045, X['night'], fontsize=16, color=mu, ha='right', va='center', alpha=a, zorder=6)
    pop, mm = day['pop'], day['mm']; wet = (pop or 0) >= 20 or (mm or 0) >= 0.1; pc = '#6c2795' if day['kind'] == 'snow' else BC['rain']
    p = (f"{X['rain']} {int(round(pop))}%" if pop is not None else f"{X['rain']} —") + (f" · {fmm(mm)} {X['mm']}" if mm is not None and mm >= 0.1 else '')
    wd_ = (f"{X['wind']} {int(round(day['wind']))} {X['ms']}" if day['wind'] is not None else f"{X['wind']} —") + (f" · {X['gust']} {int(round(day['gust']))}" if day['gust'] is not None and day['wind'] is not None and day['gust'] - day['wind'] >= 1 else '')
    g = day['gust'] or 0; wc = BC['danger'] if g >= 20 else BC['wind'] if g >= 12 else ink
    VT.fit_text(fig, x + 0.14, y + 0.176, p, 0.15, 19, fontweight='bold', color=pc if wet else mu, va='center', alpha=a, zorder=6)
    VT.fit_text(fig, x + 0.14, y + 0.128, wd_, 0.15, 19, fontweight='bold', color=wc, va='center', alpha=a, zorder=6)

CH = (0.50, 0.51, 0.484, 0.36)
def chart(fig, C, X, cur, prev=None, t=1.0):
    days = C['days']; ax = fig.add_axes(CH); ax.set_zorder(2); ax.set_facecolor('none')
    xs = np.arange(DAYS); hi = [x['tmax'] if x['tmax'] is not None else np.nan for x in days]; lo = [x['tmin'] if x['tmin'] is not None else np.nan for x in days]
    for (a_, b_, k) in ((0, 4, 'high'), (5, 9, 'mid'), (10, 14, 'prelim')): ax.axvspan(a_ - 0.5, b_ + 0.5, color=CONF_COL[k], alpha=0.08, lw=0)
    v = [q for q in hi + lo if q == q]; pad = max(2, (max(v) - min(v)) * 0.25) if v else 2; ax.set_ylim((min(v) if v else 0) - pad, (max(v) if v else 1) + pad); ax.set_xlim(-0.5, DAYS - 0.5)
    ax.axhline(0, color='#3d7be0', lw=1.0, ls=(0, (4, 2.5)), alpha=0.8, zorder=2)
    ax.plot(xs, hi, color=BC['temp'], lw=3, solid_capstyle='round', zorder=5); ax.plot(xs, lo, color=BC['night'], lw=3, solid_capstyle='round', zorder=5)
    for i_, al in ((cur, t), (prev, 1 - t)):
        if i_ is None or al <= 0.01: continue
        for arr, col in ((hi, BC['temp']), (lo, BC['night'])):
            if arr[i_] == arr[i_]:
                ax.plot([i_], [arr[i_]], 'o', ms=10, color=col, mec='white', mew=2, zorder=7, alpha=al)
                ax.annotate(f"{arr[i_]:+.0f}°".replace('+0°', '0°'), (i_, arr[i_]), xytext=(0, 12 if arr is hi else -22), textcoords='offset points', ha='center', fontsize=13, fontweight='bold', color=col, alpha=al, zorder=8)
    ax.set_yticks([]); ax.set_xticks([]); [s.set_visible(False) for s in ax.spines.values()]
    for k, (a_, b_) in zip(('high', 'mid', 'prelim'), ((0, 4), (5, 9), (10, 14))): ax.text((a_ + b_) / 2, 1.0, X['conf'][k], transform=ax.get_xaxis_transform(), ha='center', va='bottom', fontsize=11.5, fontweight='bold', color=CONF_COL[k])
    return ax

STRIP_Y0, STRIP_H = 0.222, 0.255
def strip(fig, C, X, cur, prev=None, t=1.0, shown_all=False):
    days = C['days']; x0, x1 = 0.016, 0.984; cw = (x1 - x0) / DAYS
    for i, dday in enumerate(days):
        x = x0 + i * cw; seen = shown_all or i <= max(cur, prev if prev is not None else -1); a = 1.0 if seen else 0.35
        on = (0.0 if shown_all else t if i == cur else (1 - t) if i == prev else 0.0)
        panel(fig, x + 0.002, STRIP_Y0, cw - 0.004, STRIP_H, fc='#ffffff', ec=BC['line'], lw=1.2, z=1)
        if on > 0.01: panel(fig, x + 0.002, STRIP_Y0, cw - 0.004, STRIP_H, fc='none', ec=BC['orange'], lw=3.2, z=3, alpha=on)
        cx = x + cw / 2; d = dt.date.fromisoformat(dday['date']); we = d.weekday() >= 5
        fig.text(cx, STRIP_Y0 + STRIP_H - 0.027, X['wds'][d.weekday()], fontsize=15, fontweight='bold', color=BC['danger'] if we else BC['ink'], ha='center', va='center', alpha=a, zorder=4)
        fig.text(cx, STRIP_Y0 + STRIP_H - 0.056, f"{d.day:02d}.{d.month:02d}", fontsize=12, color=BC['muted'], ha='center', va='center', alpha=a, zorder=4)
        icon_at(fig, cx, STRIP_Y0 + STRIP_H - 0.115, 74, dday['kind'], a, z=4)
        fig.text(cx, STRIP_Y0 + 0.098, tt(dday['tmax']), fontsize=19, fontweight='bold', color=BC['temp'], ha='center', va='center', alpha=a, zorder=4)
        fig.text(cx, STRIP_Y0 + 0.066, tt(dday['tmin']), fontsize=15, fontweight='bold', color=BC['night'], ha='center', va='center', alpha=a, zorder=4)
        p = dday['pop']; wet = (p or 0) >= 20
        fig.text(cx, STRIP_Y0 + 0.032, (f"{int(round(p))}%" if p is not None else '—'), fontsize=13, fontweight='bold', color=(('#6c2795' if dday['kind'] == 'snow' else BC['rain']) if wet else BC['faint']), ha='center', va='center', alpha=a, zorder=4)
        g = dday['gust'] or 0
        fig.text(cx, STRIP_Y0 + 0.011, (f"{int(round(g))}" if dday['gust'] is not None else '—'), fontsize=11, color=BC['danger'] if g >= 20 else BC['wind'] if g >= 12 else BC['muted'], ha='center', va='center', alpha=a, zorder=4)

def legend_rows(fig, C, X, cur):
    lx, ly = VC.LEGEND_POSITION
    fig.text(lx, ly, X['legend'], fontsize=VC.LABEL_SIZE, fontweight='bold', color=BC['ink'], va='center')
    x = 0.1
    for k, rng in zip(('high', 'mid', 'prelim'), ('1–5', '6–10', '11–15')):
        fig.add_artist(Rectangle((x, ly - 0.012), 0.012, 0.024, transform=fig.transFigure, fc=CONF_COL[k], ec='none', zorder=3))
        s = fig.text(x + 0.016, ly, f"{rng} · {X['conf'][k]}", fontsize=12, color=BC['muted'], va='center'); x += 0.215
    lbl = f"{X['temp_l']}   ·   {X['pop_l']}   ·   {X['gust_l']}"; fig.text(0.984, ly, lbl, fontsize=11, color=BC['muted'], ha='right', va='center')
    fig.text(lx, VC.TIMELINE_POSITION[1], X['note'], fontsize=12, fontweight='bold', color=BC['ink'], va='center')
    # the timeline: 15 steps coloured by confidence, the current one marked
    x0, x1, y, h = 0.016, 0.984, 0.07, 0.026; cw = (x1 - x0) / DAYS
    for i in range(DAYS):
        fig.add_artist(Rectangle((x0 + i * cw + 0.0015, y), cw - 0.003, h, transform=fig.transFigure, fc=CONF_COL[confidence(i + 1)], ec='none', zorder=3, alpha=0.9 if i <= cur else 0.28))
        fig.text(x0 + i * cw + cw / 2, y + h / 2, str(i + 1), fontsize=10, fontweight='bold', color='white', ha='center', va='center', zorder=4)
    fig.text(0.016, 0.037, X['models'].format(u=C['updated_txt']), fontsize=VC.SMALL_SIZE + 1, color=BC['faint'], va='center')

def render_frame(C, X, k, path, cur=None, prev=None, t=1.0, intro_a=None, summary=False, end=False):
    fig = VT.new_fig(); days = C['days']; ci = DAYS - 1 if (summary or end) else cur
    when = wdate(days[ci]['date'], X) if not (intro_a is not None) else wdate(days[0]['date'], X)
    VT.header(fig, f"{X['title_v']} · {C['name']}" if len(C['name']) < 34 else X['title_v'], when, f"{tz_label(C['tz'], X)} · " + (X['span'].format(a=1, b=DAYS) if (summary or end) else X['dayn'].format(i=(cur or 0) + 1, n=DAYS)))
    if intro_a is not None or end: cur = 0 if cur is None else cur
    if summary: summary_block(fig, C, X)
    elif intro_a is None:
        if prev is not None and t < 1: detail(fig, days[prev], X, 1 - t)
        detail(fig, days[cur if cur is not None else 0], X, t if prev is not None else 1.0)
        panel(fig, DET[0], DET[1], DET[2], DET[3], z=0)
        chart(fig, C, X, cur if cur is not None else 0, prev, t)
    strip(fig, C, X, cur if cur is not None else 0, prev, t, shown_all=summary or end)
    legend_rows(fig, C, X, DAYS - 1 if (summary or end) else (cur or 0)); VT.source(fig)
    if intro_a is not None: VT.intro(fig, intro_a, X['place_sub'], C['name'])
    if end: VT.end(fig, X['end2'], '@ObHavo_ECMWF_bot · @osmon_obhavo')
    fig.savefig(path, dpi=VT.DPI, facecolor=VT.VC.BACKGROUND_COLOR); plt.close(fig)

def summary_block(fig, C, X):
    S = C['summary']; x, y, w, h = 0.016, 0.50, 0.968, 0.38; panel(fig, x, y, w, h, z=0)
    fig.text(x + 0.02, y + h - 0.055, X['concl'], fontsize=30, fontweight='bold', color=BC['ink'], va='center', zorder=6)
    L = [X[S['trend']]]
    if S['wet']:
        ds = [dparts(q)[0] for q in S['wet'][:5]]; L.append(f"{X['wet']}: " + ', '.join(f"{q.day} {X['mons'][q.month - 1]}" for q in ds) + ('…' if len(S['wet']) > 5 else ''))
    else: L.append(X['dry'])
    if S['warm'] and S['cold'] and S['warm']['date'] != S['cold']['date']:
        a_, b_ = dparts(S['warm']['date'])[0], dparts(S['cold']['date'])[0]
        L += [f"{X['warmest']}: {a_.day} {X['mons'][a_.month - 1]} ({fT(S['warm']['t'])}°)", f"{X['coldest']}: {b_.day} {X['mons'][b_.month - 1]} ({fT(S['cold']['t'])}°)"]
    L.append(f"{X['windy']} ({X['gust']} {int(round(S['gust_max']))} {X['ms']})" if S['windy'] else X['calm'])
    for q, s in enumerate(L): VT.fit_text(fig, x + 0.03, y + h - 0.125 - q * 0.047, '•  ' + s, 0.9, 22, fontweight='semibold', color=BC['ink'], va='center', zorder=6)

def build_frames(C, X, outdir):
    """[(png, seconds)]: intro fade, every day (a short cross-fade, then a hold), the conclusion, the end card."""
    out = []; n = [0]
    def mk(**kw):
        p = outdir / f'f{n[0]:04d}.png'; n[0] += 1; render_frame(C, X, n[0], p, **kw); return str(p)
    for a in (0.35, 0.7):  out.append((mk(cur=0, intro_a=a), 0.1))
    out.append((mk(cur=0, intro_a=1.0), INTRO_SEC - 0.2))
    nx = max(1, int(round(VC.TRANSITION_DURATION * FPS / 2))); dur = VC.TRANSITION_DURATION / nx
    for i in range(DAYS):
        if i == 0: out.append((mk(cur=0), DAY_SEC)); continue
        for q in range(1, nx + 1): out.append((mk(cur=i, prev=i - 1, t=q / (nx + 1)), dur))
        out.append((mk(cur=i), DAY_SEC - VC.TRANSITION_DURATION))
    out.append((mk(summary=True), SUMMARY_SEC)); out.append((mk(end=True, cur=DAYS - 1), END_SEC))
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--lat', type=float, required=True); ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--name', default=''); ap.add_argument('--lang', default='ru'); ap.add_argument('--fixture'); ap.add_argument('--frames', default='')
    a = ap.parse_args(); lang = a.lang if a.lang in TX else 'ru'; out = Path(a.out); out.mkdir(parents=True, exist_ok=True); X = TX[lang]
    J = json.load(open(a.fixture)) if a.fixture else fetch(a.lat, a.lon)
    days, tz = prepare(J, a.lat, a.lon, now=dt.datetime.fromisoformat(J['_now']) if J.get('_now') else None)
    name = a.name.strip() or f'{a.lat:.2f}, {a.lon:.2f}'; now = dt.datetime.now(dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo; loc = now.astimezone(ZoneInfo(tz)); upd = f"{loc:%H:%M}, {tz}"
    except Exception: upd = now.strftime('%H:%M UTC')
    C = dict(days=days, name=name, lang=lang, summary=summarize(days), lat=a.lat, lon=a.lon, tz=tz, updated_txt=upd)
    meta = dict(name=name, lat=a.lat, lon=a.lon, tz=tz, lang=lang, updated=now.strftime('%Y-%m-%dT%H:%M:%SZ'), models=['ECMWF IFS'], source='Open-Meteo', days=days, summary=C['summary'],
                duration=round(INTRO_SEC + DAYS * DAY_SEC + SUMMARY_SEC + END_SEC, 1), width=VT.W, height=VT.H, fps=FPS)
    (out / 'd15.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    fd = out / '_f'; fd.mkdir(exist_ok=True)
    if a.frames:
        for k in [int(x) for x in a.frames.split(',')]:
            kw = dict(cur=min(k, DAYS - 1)); 
            if k == 100: kw = dict(summary=True)
            if k == 101: kw = dict(end=True, cur=DAYS - 1)
            if k == 102: kw = dict(cur=0, intro_a=1.0)
            render_frame(C, X, k, out / f'frame_{k}.png', **kw)
        return
    fr = build_frames(C, X, fd); VT.export(fr, out / 'd15.mp4'); shutil.rmtree(fd)
    print('done', out / 'd15.mp4', round(sum(s for _, s in fr), 1), 's', flush=True)

if __name__ == '__main__': main()
