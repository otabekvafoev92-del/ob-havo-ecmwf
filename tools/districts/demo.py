"""Osmon «Погода по районам» — the DEMO (owner's brief): for a few districts, the forecast at the DISTRICT CENTRE's coordinates (not the whole district),
from ECMWF IFS open data — 0.1° for the 72 hours (3-hourly), 0.25° for 7 and 14 days (6-hourly; the 0.1° files of those steps are five times larger).
Everything is model output (never «observed»). Outputs per district and language: card.txt (the message), h72.txt, h72.png, d7.png, d14.png, meteogram.png.

  python demo.py out --ids 181,119,…   (district indices of tools/geo/osmon_districts.json)
"""
import argparse, datetime as dt, json, math, pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'ecmwf')); import ifs
TZ = 5
NAVY = '#14233a'; ACC = '#dd5521'; GRID = '#e3e8ef'; MUTE = '#6b7785'
WD = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']}
WDs = {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']}
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
DIRS = {'ru': ['северный', 'северо-восточный', 'восточный', 'юго-восточный', 'южный', 'юго-западный', 'западный', 'северо-западный'],
        'uz': ['shimoliy', 'shimoli-sharqiy', 'sharqiy', 'janubi-sharqiy', 'janubiy', 'janubi-g‘arbiy', 'g‘arbiy', 'shimoli-g‘arbiy']}
SRC = {'ru': 'Источник: ECMWF Open Data. Модель: ECMWF IFS. Прогноз подготовлен на основе численной метеорологической модели и не является официальным прогнозом Узгидромета. За официальной информацией следует обращаться к Узгидромету.',
       'uz': 'Manba: ECMWF Open Data. Model: ECMWF IFS. Prognoz sonli meteorologik model asosida tayyorlangan va O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy ma’lumot uchun O‘zgidrometga murojaat qiling.'}


def deg(t):
    r = int(round(float(t))); return '0°' if r == 0 else f'{r:+d}°'


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def day(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"


def rh(t, td):
    es = lambda x: 6.112 * np.exp(17.62 * x / (243.12 + x)); return np.clip(100 * es(td) / es(t), 1, 100)


def feels(t, w):
    """the wind chill (Environment Canada) at T ≤ 10 °C and wind > 1.3 m/s; otherwise the air temperature (no humidity heat index in winter)"""
    v = w * 3.6
    return np.where((t <= 10) & (v > 4.8), 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16, t)


def sky(c, pr, sn, L):
    ru = L == 'ru'
    if pr >= 0.3: return ('снег' if ru else 'qor') if sn >= 0.6 * pr else ('дождь' if ru else 'yomg‘ir') if sn < 0.2 * pr else ('мокрый снег' if ru else 'qor aralash yomg‘ir')
    return [('ясно', 'ochiq'), ('малооблачно', 'kam bulutli'), ('переменная облачность', 'o‘zgaruvchan bulutli'), ('пасмурно', 'bulutli')][0 if c < 15 else 1 if c < 40 else 2 if c < 75 else 3][0 if ru else 1]


def fetch(pts):
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    t72 = now + dt.timedelta(hours=72 + 6)
    run, st = ifs.latest_run(t72, res='0p1'); off = int((now - run).total_seconds() // 3600 // 3 * 3); st = [s for s in st if off <= s <= off + 72]   # from now on, 72 h
    log('0.1°', run, st[0], '…', st[-1])
    P = ['2t', '2d', '10u', '10v', '10fg', 'tcc', 'lcc', 'tp', 'sf', 'sd', 'rsn', 'msl', 'ptype']
    A = ifs.points(run, st, P, pts, '0p1', alias={'10fg': ['10fg', '10fg3']})
    Z = ifs.orography(run, pts, '0p1')
    run2, _ = ifs.latest_run(now + dt.timedelta(days=9), res='0p25')          # the newest 00/12 run; then all its 6-hourly steps from now to 360 h
    off2 = int((now - run2).total_seconds() // 3600 // 6 * 6); st2 = [s for s in ifs.all_steps(run2) if s % 6 == 0 and off2 <= s <= 360]
    log('0.25°', run2, st2[0], '…', st2[-1])
    B = ifs.points(run2, st2, ['2t', '10u', '10v', 'tp', 'sf', 'tcc'], pts, '0p25')
    return run, st, A, Z, run2, st2, B


def series(run, st, A, j, elev, z):
    t = np.array([run + dt.timedelta(hours=s) for s in st]); corr = 0.0065 * (z - elev) if z is not None else 0.0
    T = A['2t'][:, j] - 273.15 + corr; Td = np.minimum(A['2d'][:, j] - 273.15 + corr, T)
    acc = lambda k: np.concatenate([[0], np.maximum(0, np.diff(A[k][:, j]))]) * 1000
    return dict(t=t, loc=np.array([x + dt.timedelta(hours=TZ) for x in t]), T=T, Td=Td, RH=rh(T, Td), W=np.hypot(A['10u'][:, j], A['10v'][:, j]),
                D=(np.degrees(np.arctan2(-A['10u'][:, j], -A['10v'][:, j])) + 360) % 360, G=A['10fg'][:, j], C=A['tcc'][:, j] * 100, LC=A['lcc'][:, j] * 100,
                P=acc('tp'), S=acc('sf'), MSL=A['msl'][:, j] / 100, SD=A['sd'][:, j] * 1000 / np.maximum(A['rsn'][:, j], 50) * 100, corr=corr)


def daily(run, st, B, j, elev, z, ndays, today):
    t = np.array([run + dt.timedelta(hours=s + TZ) for s in st]); corr = 0.0065 * (z - elev) if z is not None else 0.0
    T = B['2t'][:, j] - 273.15 + corr; W = np.hypot(B['10u'][:, j], B['10v'][:, j])
    P = np.concatenate([[0], np.maximum(0, np.diff(B['tp'][:, j]))]) * 1000; S = np.concatenate([[0], np.maximum(0, np.diff(B['sf'][:, j]))]) * 1000
    out = []
    for n in range(ndays):
        d = today + dt.timedelta(days=n); m = np.array([(x - dt.timedelta(hours=3)).date() == d for x in t])   # a 6-hour value belongs to the day of its middle
        if not m.any(): break
        out.append(dict(d=d, tmax=float(T[m].max()), tmin=float(T[m].min()), p=float(P[m].sum()), s=float(S[m].sum()), w=float(W[m].max()), c=float(np.nanmean(B['tcc'][m, j]) * 100), n=int(m.sum())))
    return out


# ---------------------------------------------------------------- pictures
def icon(host, box, c, p, s):
    from matplotlib.patches import Circle, Ellipse
    ax = host.inset_axes(box); ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_aspect('equal', adjustable='box'); ax.axis('off'); x = y = 0; r = 0.9
    if c < 40 and p < 0.3: ax.add_patch(Circle((x, y), r * 0.55, color='#f6b73c', zorder=3))
    if c >= 15 or p >= 0.3:
        if c < 75 and p < 0.3: ax.add_patch(Circle((x + r * 0.35, y + r * 0.3), r * 0.42, color='#f6b73c', zorder=3))
        for dx, dy, rr in ((-0.32, -0.05, 0.36), (0.05, 0.12, 0.45), (0.38, -0.05, 0.34)): ax.add_patch(Ellipse((x + dx * r * 1.2, y + dy * r), rr * r * 2.2, rr * r * 1.7, color='#c5cfdc' if p >= 0.3 else '#dfe6ef', zorder=4))
    if p >= 0.3:
        for k in range(3):
            xx = x - r * 0.45 + k * r * 0.45
            if s >= 0.6 * p: ax.plot([xx], [y - r * 0.85], marker=(6, 2, 0), ms=7, color='#5b8dd8', mew=1.6, zorder=5)
            else: ax.plot([xx, xx - r * 0.12], [y - r * 0.6, y - r * 1.0], color='#3d7ad6', lw=2.2, zorder=5)


def font():
    import matplotlib; matplotlib.rcParams['font.family'] = ['Inter', 'DejaVu Sans']


def header(fig, title, sub, L):
    H = fig.get_size_inches()[1]
    fig.text(0.03, 1 - 0.28 / H, title, fontsize=22, weight='bold', color=NAVY, va='top'); fig.text(0.03, 1 - 0.72 / H, sub, fontsize=13, color=MUTE, va='top')
    fig.text(0.97, 1 - 0.28 / H, 'osmon', fontsize=22, weight='bold', color=NAVY, ha='right', va='top')
    fig.text(0.03, 0.02, SRC[L], fontsize=8.5, color=MUTE, wrap=True)


def days_png(D, L, name, f, title, sub):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; font()
    n = len(D); rows = 1 if n <= 7 else 2; cols = 7
    fig = plt.figure(figsize=(12, 6.2 if rows == 1 else 10.5), dpi=150); fig.patch.set_facecolor('#f5f6f8')
    header(fig, title, sub, L)
    for i, d in enumerate(D):
        r, k = divmod(i, cols); h = (0.70 if rows == 1 else 0.385); y0 = (0.10 if rows == 1 else 0.475 - r * 0.41)
        ax = fig.add_axes([0.03 + k * 0.137, y0, 0.128, h]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')
        ax.add_patch(matplotlib.patches.FancyBboxPatch((0.02, 0.02), 0.96, 0.96, boxstyle='round,pad=0.0,rounding_size=0.06', fc='white', ec='#dbe2ea'))
        ax.text(0.5, 0.92, WD[L][d['d'].weekday()].capitalize(), ha='center', fontsize=10.5, weight='bold', color=NAVY)
        ax.text(0.5, 0.85, day(d['d'], L), ha='center', fontsize=9.5, color=ACC)
        icon(ax, [0.15, 0.53, 0.7, 0.26], d['c'], d['p'], d['s'])
        ax.text(0.5, 0.44, deg(d['tmax']), ha='center', fontsize=17, weight='bold', color='#c0392b' if d['tmax'] > 0 else '#2c5aa0')
        ax.text(0.5, 0.34, deg(d['tmin']), ha='center', fontsize=13, color=MUTE)
        ax.text(0.5, 0.21, f"{d['p']:.1f} {'мм' if L == 'ru' else 'mm'}".replace('.', ','), ha='center', fontsize=10, color='#2a6fb8', weight='bold')
        ax.text(0.5, 0.15, 'осадки' if L == 'ru' else 'yog‘in', ha='center', fontsize=7.5, color=MUTE)
        ax.text(0.5, 0.08, f"{d['w']:.0f} {'м/с' if L == 'ru' else 'm/s'}", ha='center', fontsize=10, color=NAVY, weight='bold')
        ax.text(0.5, 0.03, 'ветер, макс.' if L == 'ru' else 'shamol, maks.', ha='center', fontsize=7.5, color=MUTE)
    fig.savefig(f, dpi=150, facecolor=fig.get_facecolor()); plt.close(fig)


def h72_png(s, L, f, title, sub):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; import matplotlib.dates as md; font()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 7.2), dpi=150, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1], hspace=0.08, top=0.85, bottom=0.12, left=0.07, right=0.97))
    fig.patch.set_facecolor('#f5f6f8'); header(fig, title, sub, L)
    x = s['loc']
    a1.plot(x, s['T'], color=ACC, lw=2.6, marker='o', ms=4); a1.fill_between(x, s['T'], s['T'].min() - 2, color=ACC, alpha=0.08)
    for xi, ti in zip(x[::2], s['T'][::2]): a1.text(xi, ti + 0.35, deg(ti), ha='center', fontsize=9, color=NAVY)
    a1.set_ylim(s['T'].min() - 1.5, s['T'].max() + 1.5)
    a1.set_ylabel('°C'); a1.grid(color=GRID)
    a2.bar(x, s['P'], width=0.1, color='#3d7ad6', label='мм / 3 ч' if L == 'ru' else 'mm / 3 soat'); a2b = a2.twinx(); a2b.plot(x, s['W'], color=NAVY, lw=1.8); a2b.set_ylim(0, max(4, np.nanmax(s['W']) * 1.3))
    a2.set_title(('Осадки, мм за 3 ч (столбики) · ветер, м/с (линия)' if L == 'ru' else 'Yog‘in, mm / 3 soat (ustunlar) · shamol, m/s (chiziq)'), loc='left', fontsize=10, color=NAVY)
    a2.set_ylabel('мм / 3 ч' if L == 'ru' else 'mm / 3 soat', color='#3d7ad6'); a2b.set_ylabel('м/с' if L == 'ru' else 'm/s'); a2.set_ylim(0, max(1, s['P'].max() * 1.3)); a2.grid(color=GRID)
    a2.xaxis.set_major_formatter(md.DateFormatter('%H:%M\n%d.%m')); a2.xaxis.set_major_locator(md.HourLocator(byhour=[0, 6, 12, 18]))
    for d in sorted({v.date() for v in x})[1:]: [a.axvline(dt.datetime.combine(d, dt.time()), color='#9aa6b4', lw=1, ls='--') for a in (a1, a2)]
    fig.savefig(f, dpi=150, facecolor=fig.get_facecolor()); plt.close(fig)


def meteogram_png(s, L, f, title, sub):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; import matplotlib.dates as md; font()
    ru = L == 'ru'
    rows = [('T', '°C'), ('P', 'мм/3 ч' if ru else 'mm/3 s'), ('W', 'м/с' if ru else 'm/s'), ('MSL', 'гПа' if ru else 'gPa'), ('RH', '%'), ('C', '%')]
    names = dict(T=('Температура и точка росы', 'Harorat va shudring nuqtasi'), P=('Осадки (снег — голубым)', 'Yog‘in (qor — havorang)'), W=('Ветер и порывы', 'Shamol va kuchayishi'),
                 MSL=('Давление на уровне моря', 'Dengiz sathidagi bosim'), RH=('Влажность', 'Namlik'), C=('Облачность: общая и нижняя', 'Bulutlilik: umumiy va past'))
    fig, ax = plt.subplots(len(rows), 1, figsize=(12, 15), dpi=150, sharex=True, gridspec_kw=dict(hspace=0.36, top=0.91, bottom=0.07, left=0.08, right=0.97))
    fig.patch.set_facecolor('#f5f6f8'); header(fig, title, sub, L); x = s['loc']
    for a, (k, u) in zip(ax, rows):
        a.set_title(names[k][0 if ru else 1], loc='left', fontsize=11, color=NAVY, weight='bold'); a.grid(color=GRID); a.set_ylabel(u, color=MUTE)
        if k == 'T': a.plot(x, s['T'], color=ACC, lw=2.4, label='T'); a.plot(x, s['Td'], color='#3d9a6b', lw=1.8, ls='--', label='Td'); a.legend(loc='upper right', fontsize=9)
        elif k == 'P': a.bar(x, s['P'], width=0.1, color='#3d7ad6', label='всего' if ru else 'jami'); a.bar(x, s['S'], width=0.1, color='#8fc3ff', label='снег' if ru else 'qor'); a.legend(loc='upper right', fontsize=9); a.set_ylim(0, max(1, s['P'].max() * 1.3))
        elif k == 'W': a.plot(x, s['W'], color=NAVY, lw=2, label='ветер' if ru else 'shamol'); a.plot(x, s['G'], color=NAVY, lw=1.2, ls=':', label='порывы' if ru else 'kuchayishi'); a.legend(loc='upper right', fontsize=9); a.set_ylim(0, max(5, np.nanmax(s['G']) * 1.2))
        elif k == 'MSL': a.plot(x, s['MSL'], color='#6a4c93', lw=2)
        elif k == 'RH': a.fill_between(x, s['RH'], color='#3d9a6b', alpha=0.25); a.plot(x, s['RH'], color='#3d9a6b', lw=1.6); a.set_ylim(0, 100)
        else: a.fill_between(x, s['C'], color='#9aa6b4', alpha=0.45, label='общая' if ru else 'umumiy'); a.fill_between(x, s['LC'], color='#5c6b7c', alpha=0.45, label='нижняя' if ru else 'past'); a.set_ylim(0, 100); a.legend(loc='upper right', fontsize=9)
        for d in sorted({v.date() for v in x})[1:]: a.axvline(dt.datetime.combine(d, dt.time()), color='#9aa6b4', lw=1, ls='--')
    ax[-1].xaxis.set_major_formatter(md.DateFormatter('%H:%M\n%d.%m')); ax[-1].xaxis.set_major_locator(md.HourLocator(byhour=[0, 6, 12, 18]))
    fig.savefig(f, dpi=150, facecolor=fig.get_facecolor()); plt.close(fig)


# ---------------------------------------------------------------- the texts
def card(s, d7, L, name, region, place, elev, run, made):
    ru = L == 'ru'; now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=TZ)
    i = int(np.argmin([abs((x - now).total_seconds()) for x in s['loc']])); today = now.date()
    dd = d7[0] if d7 else None
    wd = DIRS[L][int(((s['D'][i] + 22.5) % 360) // 45)]
    sd = s['SD'][i]; snow = (f"{sd:.0f} см" if ru else f"{sd:.0f} sm") if sd >= 1 else ('нет' if ru else 'yo‘q')
    pr24 = float(s['P'][(np.array([x.date() for x in s['loc']]) == today)].sum())
    rl = run + dt.timedelta(hours=TZ)
    lines = [f"📍 <b>{name}</b> · {region}",
             (f"Прогноз для районного центра: {place} ({s['lat']:.2f}° с. ш., {s['lon']:.2f}° в. д., {elev} м)".replace('.', ',') if ru else f"Tuman markazi uchun prognoz: {place} ({s['lat']:.2f}° sh. k., {s['lon']:.2f}° sh. u., {elev} m)".replace('.', ',')),
             f"<i>{'Модель ECMWF IFS 0,1°, прогон' if ru else 'ECMWF IFS 0,1° modeli,'} {day(run.date(), L)} {run:%H} UTC{'' if ru else ' hisobi'} — {'модельные значения, не наблюдения станции' if ru else 'model qiymatlari, stansiya kuzatuvi emas'}</i>", '',
             f"🌡 {'Около' if ru else 'Taxminan'} {s['loc'][i]:%H:%M}: <b>{deg(s['T'][i])}</b>, {'ощущается' if ru else 'his qilinadi'} {deg(feels(s['T'][i], s['W'][i]))}",
             f"{'☀️' if s['C'][i] < 15 and s['P'][i] < 0.3 else '🌤' if s['C'][i] < 40 and s['P'][i] < 0.3 else '⛅' if s['C'][i] < 75 and s['P'][i] < 0.3 else '☁️' if s['P'][i] < 0.3 else '🌨' if s['S'][i] >= 0.6 * s['P'][i] else '🌧'} {sky(s['C'][i], s['P'][i], s['S'][i], L).capitalize()}"]
    loc = s['loc']; dm = np.array([x.date() == (today if now.hour < 15 else today + dt.timedelta(days=1)) and 9 <= x.hour <= 18 for x in loc])
    n0 = dt.datetime.combine(today if now.hour >= 6 else today - dt.timedelta(days=1), dt.time(21)); nm = np.array([n0 <= x <= n0 + dt.timedelta(hours=12) for x in loc])
    if dm.any() and nm.any(): lines.append(f"↕️ {('Днём' if now.hour < 15 else 'Завтра днём') if ru else ('Kunduzi' if now.hour < 15 else 'Ertaga kunduzi')} {'до' if ru else ''} {deg(s['T'][dm].max())}, {'ночью до' if ru else 'tunda'} {deg(s['T'][nm].min())}".replace('  ', ' '))
    lines += [f"💨 {'Ветер' if ru else 'Shamol'} {s['W'][i]:.0f} {'м/с' if ru else 'm/s'}, {wd}, {'порывы до' if ru else 'kuchayishi'} {s['G'][i]:.0f} {'м/с' if ru else 'm/s'}",
              f"💧 {'Влажность' if ru else 'Namlik'} {s['RH'][i]:.0f} % · 🧭 {s['MSL'][i]:.0f} {'гПа' if ru else 'gPa'} ({s['MSL'][i] * 0.75006:.0f} {'мм рт. ст.' if ru else 'mm sim. ust.'})",
              f"☁️ {'Облачность' if ru else 'Bulutlilik'} {s['C'][i]:.0f} %",
              f"🌧 {'Осадки за сегодня' if ru else 'Bugungi yog‘in'}: {pr24:.1f} {'мм' if ru else 'mm'}".replace('.', ','),
              f"❄️ {'Снежный покров' if ru else 'Qor qoplami'}: {snow}",
              f"🕒 {'Обновлено' if ru else 'Yangilandi'}: {day(made.date(), L)} {made:%H:%M}", '', f"<i>{SRC[L]}</i>"]
    return '\n'.join(lines)


def h72_text(s, L):
    ru = L == 'ru'; out = []; cur = None
    for x, T, P, S, W, C in zip(s['loc'], s['T'], s['P'], s['S'], s['W'], s['C']):
        if x.date() != cur: cur = x.date(); out.append(f"\n<b>{WD[L][cur.weekday()].capitalize()}, {day(cur, L)}</b>")
        out.append(f"{x:%H:%M}  {deg(T)}  {sky(C, P, S, L)}" + (f", {P:.1f} {'мм' if ru else 'mm'}".replace('.', ',') if P >= 0.1 else '') + f", {W:.0f} {'м/с' if ru else 'm/s'}")
    return (('🕒 <b>72 часа</b> · шаг модели 3 ч' if ru else '🕒 <b>72 soat</b> · model qadami 3 soat') + '\n'.join(out)).strip()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--ids', default='181'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    D = json.load(open(ROOT / 'tools/geo/osmon_districts.json'))['districts']; B = json.load(open(ROOT / 'tools/geo/osmon_borders.json'))['regions']
    P = json.load(open(ROOT / 'tools/geo/osmon_places.json'))['places']
    sel = []
    for i in map(int, a.ids.split(',')):
        c = [p for p in P if p.get('district') == i and p['kind'] in ('district_centre', 'region_centre', 'capital')]
        pl = c[0] if c else None
        sel.append(dict(i=i, d=D[i], place=pl, lat=pl['lat'] if pl else D[i]['c'][1], lon=pl['lon'] if pl else D[i]['c'][0], elev=pl['elev'] if pl else None))
    pts = [(x['lat'], x['lon']) for x in sel]
    run, st, A, Z, run2, st2, Bd = fetch(pts); made = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=TZ); today = made.date()
    for j, x in enumerate(sel):
        elev = x['elev'] if x['elev'] is not None else float(Z[j]); s = series(run, st, A, j, elev, Z[j]); s['lat'], s['lon'] = x['lat'], x['lon']
        d14 = daily(run2, st2, Bd, j, elev, Z[j], 14, today)
        m0 = np.array([x.date() == today for x in s['loc']])
        if d14 and m0.any(): d14[0]['tmax'] = max(d14[0]['tmax'], float(s['T'][m0].max())); d14[0]['tmin'] = min(d14[0]['tmin'], float(s['T'][m0].min()))
        for L in ('ru', 'uz'):
            name = x['d']['name'][L]; reg = B[x['d']['region']]['name'][L]; place = x['place']['name'][L] if x['place'] else name
            sub = (f"{reg} · {'центр' if L == 'ru' else 'markaz'}: {place}, {elev} {'м' if L == 'ru' else 'm'}")
            tag = f"{x['i']}_{L}"
            (out / f'card_{tag}.txt').write_text(card(s, d14, L, name, reg, place, elev, run, made))
            (out / f'h72_{tag}.txt').write_text(h72_text(s, L))
            h72_png(s, L, out / f'h72_{tag}.png', f"{name} · {'72 часа' if L == 'ru' else '72 soat'}", sub + ' · ECMWF IFS 0,1°, 3 ' + ('ч' if L == 'ru' else 'soat'))
            meteogram_png(s, L, out / f'meteogram_{tag}.png', f"{name} · {'метеограмма' if L == 'ru' else 'meteogramma'}", sub + ' · ECMWF IFS 0,1°')
            days_png(d14[:7], L, name, out / f'd7_{tag}.png', f"{name} · {'7 дней' if L == 'ru' else '7 kun'}", sub + ' · ECMWF IFS 0,25°, 6 ' + ('ч' if L == 'ru' else 'soat'))
            days_png(d14, L, name, out / f'd14_{tag}.png', f"{name} · {'14 дней' if L == 'ru' else '14 kun'}", sub + ' · ECMWF IFS 0,25°, 6 ' + ('ч' if L == 'ru' else 'soat'))
            log('done', tag)
    json.dump(dict(run=str(run), run2=str(run2), made=str(made), ids=[x['i'] for x in sel]), open(out / 'meta.json', 'w'))


if __name__ == '__main__':
    main()
