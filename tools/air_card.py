"""The air-quality card of the channel: one picture (1080×1350, for a phone) for the whole of Uzbekistan.
Data: out/air.npz of tools/air_video.py (CAMS, Copernicus / ECMWF, US AQI, PM2.5 at the 14 towns, hourly, 3 days ahead).
Top: the republic's average (a gauge), the cleanest and the most polluted town, the advice; below: the next 72 hours as an area chart over the
colour bands; then the 14 towns, the most polluted first, each with its bar, the category, PM2.5 and its next 24 hours.
Usage: python tools/air_card.py air.npz out [ru,uz]  →  out/air_card_{lang}.png"""
import sys, pathlib, datetime as dt
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Wedge, FancyBboxPatch, Polygon, Rectangle, Circle

for f in fm.findSystemFonts():
    if 'Inter' in pathlib.Path(f).name and 'Display' not in pathlib.Path(f).name: fm.fontManager.addfont(f)
plt.rcParams['font.family'] = ['Inter', 'DejaVu Sans']

NAVY, INK, MUTED, LINE, ORANGE, BG, CARD = '#2a3a52', '#1b2a41', '#6b7a90', '#dfe5ee', '#e9a779', '#f3f5f9', '#ffffff'
EDGE = [0, 50, 100, 150, 200, 300]
TXC = ['#2f8f45', '#a98a06', '#c96a10', '#c0392b', '#7a2a8a', '#6b1532']  # the same bands, darker: readable as text
COL = ['#5cbf63', '#f2d23f', '#f5933a', '#e0463b', '#8e3b9c', '#6b1532']
TOWNS = [('Ташкент', 'Toshkent'), ('Самарканд', 'Samarqand'), ('Бухара', 'Buxoro'), ('Нукус', 'Nukus'), ('Ургенч', 'Urganch'), ('Наманган', 'Namangan'), ('Андижан', 'Andijon'),
         ('Фергана', 'Farg‘ona'), ('Карши', 'Qarshi'), ('Термез', 'Termiz'), ('Навои', 'Navoiy'), ('Джизак', 'Jizzax'), ('Гулистан', 'Guliston'), ('Коканд', 'Qo‘qon')]
WD = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']}
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
TX = {'ru': dict(title='Качество воздуха', sub='Узбекистан · по Ташкенту', avg='В среднем по республике', clean='Чище всего', dirty='Грязнее всего', tip='Совет', out='Ближайшие 72 часа · среднее по 14 городам',
                 towns='Города · от самого загрязнённого', peak='пик', cats=['хорошо', 'умеренно', 'для чувствительных', 'вредно', 'очень вредно', 'опасно'],
                 tips=['Воздух чистый — гуляйте и проветривайте дом.', 'Воздух приемлемый. Очень чувствительным людям — меньше нагрузок на улице.', 'Детям, пожилым и астматикам лучше сократить время на улице.',
                       'Сократите прогулки и спорт на улице, закройте окна.', 'Оставайтесь дома, используйте очиститель воздуха.', 'Опасно: не выходите без необходимости.'],
                 src='CAMS (Copernicus, ECMWF) · индекс US AQI · PM2.5, мкг/м³', foot='@osmon_obhavo · @ObHavo_ECMWF_bot', now='сейчас'),
      'uz': dict(title='Havo sifati', sub='O‘zbekiston · Toshkent vaqti', avg='Respublika bo‘yicha o‘rtacha', clean='Eng toza', dirty='Eng ifloslangan', tip='Maslahat', out='Keyingi 72 soat · 14 shahar bo‘yicha o‘rtacha',
                 towns='Shaharlar · eng ifloslangandan boshlab', peak='cho‘qqi', cats=['yaxshi', 'o‘rtacha', 'sezgirlarga zararli', 'zararli', 'juda zararli', 'xavfli'],
                 tips=['Havo toza — sayr qiling, uyni shamollating.', 'Havo qoniqarli. Juda sezgir odamlar ko‘chada kamroq zo‘riqsin.', 'Bolalar, keksalar va astmatiklar ko‘chada kamroq bo‘lgani ma’qul.',
                       'Ko‘chada sayr va sportni kamaytiring, derazalarni yoping.', 'Uyda qoling, havo tozalagichdan foydalaning.', 'Xavfli: zarurat bo‘lmasa chiqmang.'],
                 src='CAMS (Copernicus, ECMWF) · US AQI indeksi · PM2.5, mkg/m³', foot='@osmon_obhavo · @ObHavo_ECMWF_bot', now='hozir')}
EN = dict(title='Air quality', sub='Uzbekistan · Tashkent time', avg='Republic average', clean='Cleanest', dirty='Most polluted', tip='Tip', out='Next 72 hours · average of 14 cities', towns='Cities · most polluted first', peak='peak', now='now',
          cats=['good', 'moderate', 'sensitive groups', 'unhealthy', 'very unhealthy', 'hazardous'], src='CAMS (Copernicus, ECMWF) · US AQI · PM2.5, µg/m³')
WD['en'] = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']; MON['en'] = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
J3 = lambda k, sep=' · ': sep.join([TX['uz'][k], TX['ru'][k], EN[k]])
TX['tri'] = dict(title=J3('title'), sub=TX['uz']['sub'], avg=J3('avg'), clean=J3('clean', ' / '), dirty=J3('dirty', ' / '), tip=J3('tip', ' / '), out=J3('out', ' · ').replace(' · 14', ' · 14'), towns='Shaharlar · Города · Cities', peak='peak',
                 cats=['yaxshi · хорошо · good', 'o‘rtacha · умеренно · moderate', 'sezgir · чувств. · sensitive', 'zararli · вредно · unhealthy', 'juda zararli · очень вредно · very bad', 'xavfli · опасно · hazardous'],
                 tips=[['Havo toza — sayr qiling.', 'Воздух чистый — гуляйте.', 'Clean air — enjoy outdoors.'], ['Havo qoniqarli.', 'Воздух приемлемый.', 'Air is acceptable.'], ['Sezgirlar ko‘chada kamroq bo‘lsin.', 'Чувствительным — меньше на улице.', 'Sensitive groups: limit time outside.'],
                       ['Sport va sayrni kamaytiring.', 'Сократите прогулки и спорт.', 'Cut outdoor exercise.'], ['Uyda qoling, derazalarni yoping.', 'Оставайтесь дома, закройте окна.', 'Stay in, close the windows.'], ['Xavfli: chiqmang.', 'Опасно: не выходите.', 'Hazardous: stay inside.']],
                 src=EN['src'], foot='@osmon_obhavo · @ObHavo_ECMWF_bot', now='now')
W, H = 1080, 1350


def band(v):
    return int(np.searchsorted(EDGE[1:], v, side='right')) if v == v else 0


def txt(ax, x, y, s, size, color=INK, w='normal', ha='left', va='center', **k):
    return ax.text(x, y, s, fontsize=size * 0.72, color=color, fontweight=w, ha=ha, va=va, **k)


def card(ax, x, y, w, h, r=18, fc=CARD, ec=LINE):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=1.2))


def draw(D, lang, out, now=None):
    X = TX[lang]; times = [dt.datetime.fromisoformat(str(t)) for t in D['times']]
    now = now or dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    k0 = next((k for k, t in enumerate(times) if t >= now), 0); loc = lambda t: t + dt.timedelta(hours=5)
    A, P = D['t_us_aqi'], D['t_pm2_5']; n = len(times)
    cur = A[:, k0]; avg = float(np.nanmean(cur)); order = np.argsort(-cur)
    ci = int(np.nanargmin(cur)); di = int(np.nanargmax(cur)); L = 0 if lang == 'ru' else 1; T3_ = lang == 'tri'; tn = lambda i: (TOWNS[i][1] if T3_ else TOWNS[i][L])
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off'); fig.patch.set_facecolor(BG)
    # header
    ax.add_patch(Rectangle((0, 0), W, 120, fc=NAVY, ec='none'))
    ax.add_patch(Circle((62, 60), 24, fc='none', ec='white', lw=4)); ax.add_patch(Circle((62, 60), 8, fc=ORANGE, ec='none'))
    txt(ax, 104, 60, 'osmon', 25, 'white', 'bold')
    lt = loc(times[k0]); txt(ax, W - 40, 44, f"{WD['en' if T3_ else lang][lt.weekday()].capitalize()} · {lt.day} {MON['en' if T3_ else lang][lt.month - 1]}", 21, ORANGE, 'bold', ha='right')
    txt(ax, W - 40, 82, f"{lt:%H}:00 · {X['sub'].split(' · ')[1]}", 15, '#a9bdd6', ha='right')
    txt(ax, 250, 60, X['title'], 20 if T3_ else 31, 'white', 'bold')
    # hero: the gauge
    card(ax, 30, 145, 1020, 300)
    cx, cy, R = 300, 380, 190
    for i in range(5):
        a0, a1 = 180 - 180 * EDGE[i] / 300, 180 - 180 * EDGE[i + 1] / 300
        ax.add_patch(Wedge((cx, cy), R, -a0, -a1, width=44, fc=COL[i], ec='white', lw=3))  # y axis is inverted: angles go the other way
    ang = np.radians(180 - 180 * min(avg, 300) / 300); px, py = cx + (R - 22) * np.cos(ang), cy - (R - 22) * np.sin(ang)
    ax.add_patch(Circle((px, py), 17, fc='white', ec=INK, lw=4, zorder=5)); ax.add_patch(Circle((px, py), 6, fc=COL[band(avg)], ec='none', zorder=6))
    txt(ax, cx, cy - 62, f'{avg:.0f}', 64, INK, 'bold', ha='center'); txt(ax, cx, cy - 6, X['cats'][band(avg)], 12.5 if T3_ else 19, TXC[band(avg)], 'bold', ha='center')
    txt(ax, cx, cy + 40, X['avg'], 11 if T3_ else 15, MUTED, ha='center')
    for v in (0, 50, 100, 150, 200, 300):
        a = np.radians(180 - 180 * v / 300); txt(ax, cx + (R + 24) * np.cos(a), cy - (R + 24) * np.sin(a), str(v), 11, MUTED, ha='center')
    # the cleanest / the most polluted / the advice
    for j, (lab, i) in enumerate(((X['clean'], ci), (X['dirty'], di))):
        y = 190 + j * 82; ax.add_patch(Rectangle((560, y - 28), 6, 56, fc=COL[band(cur[i])], ec='none'))
        txt(ax, 584, y - 14, lab, 11 if T3_ else 13.5, MUTED); txt(ax, 584, y + 14, f"{tn(i)}", 22, INK, 'bold'); txt(ax, 1030, y + 6, f'{cur[i]:.0f}', 34, TXC[band(cur[i])], 'bold', ha='right')
    b = band(float(np.nanmax(cur))); tip = X['tips'][max(band(avg), min(b, 3))]
    txt(ax, 560, 365, X['tip'], 12 if T3_ else 13.5, MUTED)
    import textwrap
    for q, line in enumerate(tip if T3_ else textwrap.wrap(tip, 38)[:3]): txt(ax, 560, 392 + q * 22, line, 13.5 if T3_ else 15.5, INK)
    # the next 72 hours
    card(ax, 30, 465, 1020, 262)
    txt(ax, 56, 492, X['out'], 13 if T3_ else 15, INK, 'bold')
    m = min(n, k0 + 73); xs = np.arange(k0, m); ys = np.nanmean(A[:, k0:m], axis=0)
    x0, x1, y0, y1 = 96, 1022, 700, 520; top = max(80.0, float(np.nanmax(ys)) * 1.5)
    X_ = lambda k: x0 + (k - k0) / max(1, (m - 1 - k0)) * (x1 - x0); Y_ = lambda v: y0 - (y0 - y1) * min(v, top) / top
    for i in range(6):
        lo, hi = EDGE[i], min(EDGE[i + 1], top)
        if lo >= top: break
        ax.add_patch(Rectangle((x0, Y_(hi)), x1 - x0, Y_(lo) - Y_(hi), fc=COL[i], ec='none', alpha=0.13))
        txt(ax, x0 - 10, Y_(lo), str(lo), 10.5, MUTED, ha='right')
    px_ = [X_(k) for k in xs]; py_ = [Y_(v) for v in ys]
    ax.add_patch(Polygon([(px_[0], y0)] + list(zip(px_, py_)) + [(px_[-1], y0)], fc=NAVY, ec='none', alpha=0.10)); ax.plot(px_, py_, color=NAVY, lw=3.2, solid_capstyle='round')
    pk = int(np.nanargmax(ys)); ax.add_patch(Circle((px_[pk], py_[pk]), 7, fc=COL[band(ys[pk])], ec=NAVY, lw=2.5, zorder=5))
    txt(ax, min(max(px_[pk], 150), 960), py_[pk] - 22, f"{X['peak']} {ys[pk]:.0f}", 13, INK, 'bold', ha='center')
    for k in xs:
        t = loc(times[k])
        if t.hour == 0 or k == k0:
            ax.plot([X_(k)] * 2, [y0, y0 + 8], color=MUTED, lw=1.2); txt(ax, X_(k) + 4, y0 + 20, f"{WD['en' if T3_ else lang][t.weekday()][:3].capitalize()} {t:%d.%m}" if t.hour == 0 else X['now'], 11.5, MUTED)
    # the towns
    txt(ax, 56, 756, X['towns'], 15, INK, 'bold')
    y = 782; rh = 36.5
    for r, i in enumerate(order):
        yy = y + r * rh; v = cur[i]; c = COL[band(v)]
        if r % 2 == 0: ax.add_patch(FancyBboxPatch((30, yy - rh / 2 + 3), 1020, rh - 3, boxstyle='round,pad=0,rounding_size=10', fc='#e9edf4', ec='none', alpha=0.55))
        ax.add_patch(Circle((58, yy + 2), 8, fc=c, ec='none')); txt(ax, 80, yy + 2, tn(i), 17, INK, 'bold')
        if T3_: txt(ax, 80 + 12.4 * len(TOWNS[i][1]) + 8, yy + 3, TOWNS[i][0], 11, MUTED)
        ax.add_patch(FancyBboxPatch((252, yy - 5), 230, 14, boxstyle='round,pad=0,rounding_size=7', fc='#d7deea', ec='none'))
        ax.add_patch(FancyBboxPatch((252, yy - 5), max(14, 230 * min(v, 200) / 200), 14, boxstyle='round,pad=0,rounding_size=7', fc=c, ec='none'))
        txt(ax, 530, yy + 2, f'{v:.0f}', 20, INK, 'bold', ha='right'); txt(ax, 546, yy + 2, X['cats'][band(v)], 9.5 if T3_ else 12.5, TXC[band(v)], 'bold')
        txt(ax, 828, yy + 2, f'PM2.5 {P[i, k0]:.0f}', 12.5, MUTED, ha='right')
        s = A[i, k0:min(n, k0 + 25)]; sx = np.linspace(850, 1030, len(s)); lo_, hi_ = 0, max(60.0, float(np.nanmax(s)) * 1.1)
        sy = yy + 12 - 22 * np.clip(s, 0, hi_) / hi_
        ax.plot(sx, sy, color=NAVY, lw=2.2, solid_capstyle='round'); ax.add_patch(Circle((sx[int(np.nanargmax(s))], sy[int(np.nanargmax(s))]), 3.6, fc=COL[band(float(np.nanmax(s)))], ec=NAVY, lw=1.2, zorder=5))
    # legend and source
    ly = 1318
    for i in range(6):
        ax.add_patch(Rectangle((40 + i * 66, ly - 7), 60, 14, fc=COL[i], ec='none'))
    txt(ax, 446, ly, '0 · 50 · 100 · 150 · 200 · 300+', 12, MUTED)
    txt(ax, W - 36, ly - 10, X['foot'], 12, NAVY, 'bold', ha='right'); txt(ax, W - 36, ly + 10, X['src'], 10.5, MUTED, ha='right')
    pathlib.Path(out).mkdir(parents=True, exist_ok=True); p = pathlib.Path(out) / f'air_card_{lang}.png'
    fig.savefig(p, dpi=100, facecolor=BG); plt.close(fig); return p


if __name__ == '__main__':
    D = np.load(sys.argv[1], allow_pickle=True); out = sys.argv[2]
    for lang in (sys.argv[3] if len(sys.argv) > 3 else 'ru,uz').split(','): print(draw(D, lang, out))
