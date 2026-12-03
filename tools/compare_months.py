"""«This month against the same month a year ago» for Tashkent: the daily mean temperature and the precipitation that fell, the actual days (station
observations: SYNOP reports of WMO station 38457 through OGIMET) and the rest of the month from the ECMWF forecast (branch "points", points.json).
Not Uzhydromet's data and not a reanalysis: the reports the station itself transmits, as OGIMET collects them. → out/compare_{ru,uz,en}.png, out/compare.json
Usage: python tools/compare_months.py out [points.json]"""
import sys as _s, pathlib as _p; _s.path.insert(0, str(_p.Path(__file__).resolve().parent))
import datetime as dt, json, sys, time, pathlib, calendar
import numpy as np, requests
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

WMO, TZ = '38457', 5
S = requests.Session(); S.headers['User-Agent'] = 'Osmon weather bot (github.com/otabekvafoev92-del/ob-havo-ecmwf)'
NAVY, MUT, ORG, GREY, BLUE, PAPER = '#2b3a4e', '#6b7b8f', '#e0895a', '#9aa8b7', '#4f8cc4', '#f3f5f7'
MON = {'ru': ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'], 'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
MON_GEN = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}


def synop_lines(beg, end):
    """Raw SYNOP lines of the station between two UTC datetimes (OGIMET, in pieces of 8 days)."""
    out = []; t = beg
    while t < end:
        t2 = min(t + dt.timedelta(days=8), end)
        for k in range(4):
            try:
                r = S.get('https://www.ogimet.com/cgi-bin/getsynop', params=dict(block='38', begin=t.strftime('%Y%m%d%H00'), end=t2.strftime('%Y%m%d%H59')), timeout=120)
                if r.ok and ('AAXX' in r.text or not r.text.strip()): out += [l for l in r.text.splitlines() if l.startswith(WMO + ',')]; break
                print('ogimet', r.status_code, r.text[:120], flush=True)
            except requests.RequestException as e: print('ogimet', e, flush=True)
            time.sleep(30 * (k + 1))
        else: print('piece failed', t, flush=True)
        t = t2; time.sleep(3)
    return out


def daily(lines):
    """{local date: {'t': mean °C, 'rr': mm, 'n': reports}} from SYNOP lines (local day = UTC + 5 h)."""
    import obs_video as O
    T, R = {}, {}
    for line in lines:
        p = line.split(',', 6)
        if len(p) < 7: continue
        u = dt.datetime(int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5])); o = O.decode(p[6])
        if not o: continue
        d = (u + dt.timedelta(hours=TZ)).date()
        if 't' in o: T.setdefault(d, {})[u] = o['t']
        if o.get('rr') is not None and o.get('rt') in ('1', '2') and u.hour in (0, 6, 12, 18): R.setdefault(d, {})[u] = o['rr']
    out = {}
    for d, v in T.items():
        if len(v) >= 4: out[d] = dict(t=float(np.mean(list(v.values()))), rr=float(sum(R.get(d, {}).values())), n=len(v))
    return out


def forecast_days(points, days):
    """Mean temperature and precipitation per local day from the ECMWF hourly points of Tashkent."""
    P = points['points']['tashkent']; out = {}
    tm = [dt.datetime.fromisoformat(x) for x in P['time']]
    for d in days:
        ix = [i for i, x in enumerate(tm) if x.date() == d]
        if len(ix) < 20: continue
        t = np.array([P['temperature_2m'][i] for i in ix], float); pr = np.array([P['precipitation'][i] or 0 for i in ix], float)
        out[d] = dict(t=float(np.nanmean(t)), rr=float(np.nansum(pr)))
    return out


def f1(v, lang): return f'{v:.1f}'.replace('.', ',') if lang == 'ru' else f'{v:.1f}'
def tt(v): r = round(v); return '0°' if r == 0 else f"{'+' if r > 0 else '−'}{abs(r)}°"


def verdict(lang, mon, dT, pa, pb, nd):
    M = MON[lang][mon - 1]
    if lang == 'ru':
        ts = 'почти как год назад' if abs(dT) < 0.5 else f'на {f1(abs(dT), lang)}° {"теплее" if dT > 0 else "холоднее"}, чем год назад'
        ps = 'осадков почти нет в оба года' if max(pa, pb) < 1 else f'осадков {"больше" if pa > pb else "меньше"}: {pa:.0f} мм против {pb:.0f} мм'
        return f'{M.capitalize()} {ts}; {ps}'
    if lang == 'uz':
        ts = 'o‘tgan yilga deyarli o‘xshash' if abs(dT) < 0.5 else f'o‘tgan yilga qaraganda {f1(abs(dT), lang)}° {"iliqroq" if dT > 0 else "sovuqroq"}'
        ps = 'ikkala yilda ham yog‘in deyarli yo‘q' if max(pa, pb) < 1 else f'yog‘in {"ko‘proq" if pa > pb else "kamroq"}: {pa:.0f} mm, o‘tgan yili {pb:.0f} mm'
        return f'{M.capitalize()} {ts}; {ps}'
    ts = 'about the same as a year ago' if abs(dT) < 0.5 else f'{f1(abs(dT), lang)}° {"warmer" if dT > 0 else "colder"} than a year ago'
    ps = 'almost no precipitation in either year' if max(pa, pb) < 1 else f'{"more" if pa > pb else "less"} precipitation: {pa:.0f} mm against {pb:.0f} mm'
    return f'{M} is {ts}; {ps}'


SRC = {'ru': 'Факт: наблюдения метеостанции Ташкент (сводки SYNOP, собраны OGIMET) — это не данные Узгидромета и не реанализ. Прогноз: ECMWF IFS. Неофициальная погода.',
       'uz': 'Fakt: Toshkent meteostansiyasi kuzatuvlari (SYNOP hisobotlari, OGIMET yig‘gan) — O‘zgidromet ma’lumoti ham, reanaliz ham emas. Prognoz: ECMWF IFS. Norasmiy ob-havo.',
       'en': 'Actual: Tashkent weather station observations (SYNOP reports collected by OGIMET) — not Uzhydromet data and not a reanalysis. Forecast: ECMWF IFS. Unofficial weather.'}
TXT = {'ru': dict(title='Ташкент · {m} {y} и {y0}', temp='Средняя температура за сутки, °C', prec='Осадки с начала месяца, мм', now='этот год', before='год назад', fc='прогноз', c1='Температура', c2='Осадки', warm='теплее', cold='холоднее', more='больше', less='меньше', d='дни месяца', diff='Разница с прошлым годом', mm='мм'),
       'uz': dict(title='Toshkent · {m} {y} va {y0}', temp='Sutkalik o‘rtacha harorat, °C', prec='Oy boshidan yog‘in, mm', now='bu yil', before='o‘tgan yil', fc='prognoz', c1='Harorat', c2='Yog‘in', warm='iliqroq', cold='sovuqroq', more='ko‘proq', less='kamroq', d='oy kunlari', diff='O‘tgan yilga nisbatan farq', mm='mm'),
       'en': dict(title='Tashkent · {m} {y} and {y0}', temp='Daily mean temperature, °C', prec='Precipitation since the start of the month, mm', now='this year', before='a year ago', fc='forecast', c1='Temperature', c2='Precipitation', warm='warmer', cold='colder', more='more', less='less', d='days of the month', diff='Difference from last year', mm='mm')}


def draw(lang, y, mon, A, B, FC, last_actual, path):
    X = TXT[lang]; nd = calendar.monthrange(y, mon)[1]; days = list(range(1, nd + 1))
    ta = [A[dt.date(y, mon, d)]['t'] if dt.date(y, mon, d) in A else np.nan for d in days]
    tb = [B[dt.date(y - 1, mon, d)]['t'] if dt.date(y - 1, mon, d) in B else np.nan for d in days]
    tf = [FC[dt.date(y, mon, d)]['t'] if dt.date(y, mon, d) in FC else np.nan for d in days]
    def cum(src, yy, f=None):
        c, s = [], 0.0
        for d in days:
            k = dt.date(yy, mon, d); v = src.get(k)
            if v is None and f is not None: v = f.get(k)
            s += v['rr'] if v else 0; c.append(s if (v is not None) else np.nan)
        return c
    ca, cb = cum(A, y, FC), cum(B, y - 1)
    both = [d for d in days if dt.date(y, mon, d) in A and dt.date(y - 1, mon, d) in B]
    dT = float(np.mean([A[dt.date(y, mon, d)]['t'] - B[dt.date(y - 1, mon, d)]['t'] for d in both])) if both else 0.0
    pa = float(sum(A[dt.date(y, mon, d)]['rr'] for d in both)); pb = float(sum(B[dt.date(y - 1, mon, d)]['rr'] for d in both))
    fig = plt.figure(figsize=(16, 9), dpi=100); fig.patch.set_facecolor(PAPER)
    fig.text(.04, .93, X['title'].format(m=MON[lang][mon - 1].capitalize() if lang != 'en' else MON['en'][mon - 1], y=y, y0=y - 1), fontsize=30, fontweight='bold', color=NAVY, va='center')
    fig.text(.04, .875, verdict(lang, mon, dT, pa, pb, len(both)), fontsize=17, color=MUT, va='center')
    ax = fig.add_axes([.06, .43, .62, .36]); ax.set_facecolor('white')
    ax.plot(days, tb, color=GREY, lw=3, label=X['before']); ax.plot(days, ta, color=ORG, lw=4, label=X['now'], solid_capstyle='round')
    if last_actual and not np.all(np.isnan(tf)):
        k = days.index(last_actual); ax.plot(days[k:], [ta[k]] + tf[k + 1:], color=ORG, lw=3, ls=(0, (3, 3)), label=X['fc'])
    ax.axhline(0, color='#c7d0da', lw=1, ls='--'); ax.set_xlim(1, nd); ax.set_title(X['temp'], loc='left', fontsize=13, color=MUT, pad=26)
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(colors=MUT, labelsize=11); ax.legend(frameon=False, fontsize=12, loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=3)
    ax2 = fig.add_axes([.06, .12, .62, .22]); ax2.set_facecolor('white')
    ax2.fill_between(days, cb, color='#d5dde6', step='mid', label=X['before']); ax2.step(days, ca, where='mid', color=BLUE, lw=3.5, label=X['now'])
    ax2.set_xlim(1, nd); ax2.set_title(X['prec'], loc='left', fontsize=13, color=MUT)
    for s in ax2.spines.values(): s.set_visible(False)
    ax2.tick_params(colors=MUT, labelsize=11)
    # the cards on the right
    cards = [(X['c1'], f"{'+' if dT > 0 else '−' if dT < 0 else ''}{f1(abs(dT), lang)}°", X['warm'] if dT > 0 else X['cold'], ORG), (X['c2'], f"{pa:.0f} {X['mm']}", f"{pb:.0f} {X['mm']} — {X['before']}", BLUE)]
    fig.text(.72, .79, X['diff'], fontsize=14, color=MUT)
    for j, (a, b, c, col) in enumerate(cards):
        y0 = .55 - j * .24; fig.patches.append(FancyBboxPatch((.72, y0), .24, .2, boxstyle='round,pad=0,rounding_size=.012', transform=fig.transFigure, fc='white', ec='#dde3ea'))
        fig.text(.735, y0 + .15, a, fontsize=14, color=MUT); fig.text(.735, y0 + .08, b, fontsize=36, fontweight='bold', color=col); fig.text(.735, y0 + .03, c, fontsize=13, color=NAVY)
    import textwrap
    fig.text(.04, .035, '\n'.join(textwrap.wrap(SRC[lang], 150)), fontsize=10, color=MUT, va='center')
    fig.savefig(path, facecolor=PAPER); plt.close(fig)
    return dict(dT=round(dT, 2), pa=round(pa, 1), pb=round(pb, 1), days=len(both), text=verdict(lang, mon, dT, pa, pb, len(both)))


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ); y, mon = now.year, now.month
    last = now.date() - dt.timedelta(days=1)  # the last complete local day
    if last.month != mon: last = None  # the 1st of the month: nothing complete yet this month
    b0 = dt.datetime(y - 1, mon, 1) - dt.timedelta(hours=TZ); b1 = dt.datetime(y - 1, mon, calendar.monthrange(y - 1, mon)[1], 23) + dt.timedelta(hours=1)
    a0 = dt.datetime(y, mon, 1) - dt.timedelta(hours=TZ)
    B = daily(synop_lines(b0, b1)); A = daily(synop_lines(a0, dt.datetime.utcnow())) if last else {}
    print('days this year', len(A), 'last year', len(B), flush=True)
    if not B or not A: raise SystemExit('not enough observations')
    FC = {}
    if len(sys.argv) > 2 and pathlib.Path(sys.argv[2]).exists():
        FC = forecast_days(json.load(open(sys.argv[2])), [dt.date(y, mon, d) for d in range(1, calendar.monthrange(y, mon)[1] + 1) if dt.date(y, mon, d) > last])
    meta = {}
    for lang in ('ru', 'uz', 'en'): meta[lang] = draw(lang, y, mon, A, B, FC, last.day if last else None, out / f'compare_{lang}.png')
    json.dump({'made': now.strftime('%Y-%m-%dT%H:%M'), 'month': mon, 'year': y, 'meta': meta}, open(out / 'compare.json', 'w'), ensure_ascii=False)
    print(meta['ru'], flush=True)


if __name__ == '__main__': main()
