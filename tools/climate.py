"""Uzbekistan's weather history (ERA5 through the Open-Meteo archive, 1940 → a few days ago) for the channel's two rubrics:
  «Bu kun tarixda» — this date's records since 1940 (hottest, coldest, wettest, snowiest) in six cities, and today's forecast against them;
  «Oy yakuni» — the month that ended, against the 1991–2020 norm (prob/lfl_norm.json) and the same month last year, in the 14 regions.
Usage:
  python3 tools/climate.py update  CACHE.json           # build or extend the six cities' daily series (kept on branch "climate")
  python3 tools/climate.py history CACHE.json OUT YYYY-MM-DD   → OUT/history_uz.png, history_ru.png, history.json
  python3 tools/climate.py month   OUT YYYY-MM          → OUT/month_uz.png, month_ru.png, month.json
"""
import ast, json, pathlib, sys, time, datetime as dt
import numpy as np, requests
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches
from matplotlib.patches import FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'prob'))
from brand import mark  # noqa: E402

_src = (ROOT / 'tools' / 'lfl.py').read_text()
P = next(ast.literal_eval(n.value) for n in ast.parse(_src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'P')  # (id, ru, uz, lat, lon, iso)
PD = {p[0]: p for p in P}
FROM = 1979  # records from the satellite era: before it the reanalysis has few observations and its extremes are less sure
HIST = [p[0] for p in P]  # all 14: the capital and every region's centre
V = ['temperature_2m_max', 'temperature_2m_min', 'precipitation_sum', 'snowfall_sum']; K = ['tx', 'tn', 'pr', 'sn']
NAVY, AMBER = '#0B2545', '#FFB020'
MO = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
      'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
MON = {'uz': ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'],
       'ru': ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']}


def archive(lat, lon, a, b, vars_=V):
    for n in range(6):
        try:
            r = requests.get('https://archive-api.open-meteo.com/v1/archive', params=dict(latitude=lat, longitude=lon, start_date=a, end_date=b,
                             daily=','.join(vars_), timezone='Asia/Tashkent'), timeout=300)
            if r.ok: return r.json()['daily']
            print('retry', lat, lon, r.status_code, r.text[:150], flush=True)
        except requests.RequestException as e: print('retry', e, flush=True)
        time.sleep(60 * (n + 1))
    raise RuntimeError('archive failed')


def recent(lat, lon, days=10, vars_=V):  # the last days the archive does not have yet: the forecast service's own past days
    r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=lat, longitude=lon, past_days=days, forecast_days=1,
                     daily=','.join(vars_), timezone='Asia/Tashkent'), timeout=120)
    r.raise_for_status(); return r.json()['daily']


# ---- the cache: {id: {start, tx, tn, pr, sn}} — whole days from 1940-01-01, None where missing
def update(path):
    path = pathlib.Path(path); C = json.load(open(path)) if path.exists() else {}
    end = (dt.date.today() - dt.timedelta(days=6)).isoformat()
    for pid in HIST:
        p = PD[pid]; c = C.get(pid)
        if not c:  # new places from 1979 (the records count from then; half the free API's cost of a full history)
            d = archive(p[3], p[4], f'{FROM}-01-01', end); C[pid] = {'start': d['time'][0], **{k: d[v] for k, v in zip(K, V)}}
            print(pid, 'built', len(d['time']), flush=True); time.sleep(20); continue
        n = len(c['tx']); have = (dt.date.fromisoformat(c['start']) + dt.timedelta(days=n - 1))
        if have.isoformat() >= end: continue
        a = (have - dt.timedelta(days=10)).isoformat(); d = archive(p[3], p[4], a, end)  # re-take the last 10 days too (ERA5T gets final)
        cut = (dt.date.fromisoformat(a) - dt.date.fromisoformat(c['start'])).days
        for k, v in zip(K, V): c[k] = c[k][:cut] + d[v]
        print(pid, 'extended to', end, flush=True)
    json.dump(C, open(path, 'w'), separators=(',', ':'))


def fmt(v, lang, plus=True, dec=1):
    s = f"{v:.{dec}f}"
    if plus and v > 0: s = '+' + s
    s = s.replace('-', '−')
    return s.replace('.', ',') if lang == 'ru' else s


# ---- «Bu kun tarixda»
TXH = {'uz': dict(title='Bu kun tarixda', sub='{d} · 1979-yildan beri', hot='Eng issiq', cold='Eng sovuq', wet='Eng ko‘p yog‘in', snow='Eng qalin qor',
                  today='Bugun prognoz', mm='mm', cm='sm', src='Ma’lumot: meteostansiyalar kuzatuvi (O‘zgidromet; NOAA GHCN-Daily / GSOD arxivi), 1979–{y}.',
                  none='qor bo‘lmagan', city='Boshqa shaharlarda bu kun'),
       'ru': dict(title='Этот день в истории', sub='{d} · с 1979 года', hot='Самое тёплое', cold='Самое холодное', wet='Больше всего осадков', snow='Самый глубокий снег',
                  today='Прогноз на сегодня', mm='мм', cm='см', src='Данные: наблюдения метеостанций (Узгидромет; архив NOAA GHCN-Daily / GSOD), 1979–{y}.',
                  none='снега не было', city='В других городах в этот день')}


def records(c, md, keys=K):
    s = dt.date.fromisoformat(c['start']); out = {}
    for k in keys:
        best = None
        for i, v in enumerate(c[k]):
            if v is None: continue
            d = s + dt.timedelta(days=i)
            if (d.month, d.day) != md or d.year < FROM: continue
            if best is None or (v < best[0] if k == 'tn' else v > best[0]): best = (v, d.year)
        out[k] = best
    return out


def today_fc(p):
    r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=p[3], longitude=p[4], forecast_days=1,
                     daily='temperature_2m_max,temperature_2m_min', timezone='Asia/Tashkent'), timeout=60)
    r.raise_for_status(); d = r.json()['daily']; return d['temperature_2m_max'][0], d['temperature_2m_min'][0]


def history(cache, out, day):
    C = json.load(open(cache)); d = dt.date.fromisoformat(day); md = (d.month, d.day); out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    R = {pid: records(C[pid], md, ['tx', 'tn', 'pr', 'sd']) for pid in HIST if pid in C and records(C[pid], md, ['tx'])['tx']}  # the station cache (tools/stations.py)
    fc = today_fc(PD['tashkent'])
    last_year = max(dt.date.fromisoformat(C[pid]['start']).year + (len(C[pid]['tx']) - 1) // 365 for pid in R)
    for lang in ('uz', 'ru'):
        X = TXH[lang]; nm = (lambda pid: PD[pid][2] if lang == 'uz' else PD[pid][1])
        fig = plt.figure(figsize=(10.8, 13.5), dpi=100); fig.patch.set_facecolor(NAVY)
        mark(fig, 0.075, 0.955, 54)
        fig.text(0.13, 0.955, 'osmon', fontsize=24, fontweight='bold', color='white', va='center')
        fig.text(0.06, 0.885, X['title'], fontsize=50, fontweight='bold', color='white', va='center')
        fig.text(0.06, 0.835, X['sub'].format(d=f"{d.day} {MO[lang][d.month - 1]}"), fontsize=24, fontweight='bold', color=AMBER, va='center')
        # Tashkent: four tiles in a row
        t = R['tashkent']; [t.setdefault(k, None) for k in ('tx', 'tn', 'pr', 'sd')]; fig.text(0.06, 0.79, nm('tashkent'), fontsize=28, fontweight='bold', color='white', va='center')
        snow_ok = t['sd'] is not None and t['sd'][0] is not None and t['sd'][0] >= 1
        tiles = [('hot', '#e8452c', fmt(t['tx'][0], lang) + '°', t['tx'][1]), ('cold', '#4ea3ff', fmt(t['tn'][0], lang) + '°', t['tn'][1]),
                 ('wet', '#2bb3a8', f"{fmt(t['pr'][0], lang, False)} {X['mm']}", t['pr'][1]),
                 ('snow', '#c9b8ff', (f"{fmt(t['sd'][0], lang, False, 0)} {X['cm']}" if snow_ok else '—'), t['sd'][1] if snow_ok else '')]
        for i, (k, col, val, yr) in enumerate(tiles):
            x0 = 0.06 + i * 0.225; y0 = 0.635
            fig.patches.append(FancyBboxPatch((x0, y0), 0.205, 0.125, boxstyle='round,pad=0,rounding_size=0.015', transform=fig.transFigure, fc=(1, 1, 1, 0.07), ec=col, lw=2))
            fig.text(x0 + 0.012, y0 + 0.1, X[k], fontsize=13 if len(X[k]) <= 16 else 11 if len(X[k]) <= 20 else 10, fontweight='bold', color=col, va='center')
            fig.text(x0 + 0.012, y0 + 0.058, val, fontsize=24 if len(val) < 8 else 18, fontweight='bold', color='white', va='center')
            if yr: fig.text(x0 + 0.012, y0 + 0.02, str(yr), fontsize=15, fontweight='bold', color=AMBER, va='center')
        fig.text(0.06, 0.595, f"{X['today']}: {fmt(fc[1], lang, dec=0)}°…{fmt(fc[0], lang, dec=0)}°", fontsize=19, fontweight='bold', color='white', va='center',
                 bbox=dict(boxstyle='round,pad=0.4', fc=(1, 0.69, 0.13, 0.22), ec=AMBER))
        # every region: the warmest and the coldest on this date, and the most snow
        y = 0.545; fig.text(0.06, y, X['city'], fontsize=17, fontweight='bold', color='#c9d6e3', va='center')
        hdr = {'uz': ('eng issiq', 'eng sovuq', 'eng qalin qor'), 'ru': ('теплее всего', 'холоднее всего', 'глубже всего снег')}[lang]
        for xh, h in zip((0.47, 0.67, 0.85), hdr): fig.text(xh, y - 0.03, h, fontsize=11.5, color='#9fb3c8', va='center', ha='center')
        for jn, pid in enumerate([p for p in HIST if p != 'tashkent' and p in R]):
            r = R[pid]; yy = y - 0.062 - jn * 0.0335
            if jn % 2 == 0: fig.patches.append(matplotlib.patches.Rectangle((0.05, yy - 0.0162), 0.9, 0.0324, transform=fig.transFigure, color=(1, 1, 1, 0.04)))
            name = nm(pid).replace(' (Nurafshon)', '').replace(' (Нурафшон)', '')
            fig.text(0.06, yy, name, fontsize=15, color='white', va='center', fontweight='bold')
            fig.text(0.47, yy, f"{fmt(r['tx'][0], lang)}° ({r['tx'][1]})" if r.get('tx') else '—', fontsize=14.5, color='#ff8a75', va='center', ha='center', fontweight='bold')
            fig.text(0.67, yy, f"{fmt(r['tn'][0], lang)}° ({r['tn'][1]})" if r.get('tn') else '—', fontsize=14.5, color='#8cc4ff', va='center', ha='center', fontweight='bold')
            sv = r['sd']; fig.text(0.85, yy, (f"{fmt(sv[0], lang, False, 0)} {X['cm']} ({sv[1]})" if sv and sv[0] and sv[0] >= 1 else '—'), fontsize=14, color='#d9ccff', va='center', ha='center', fontweight='bold')
        fig.text(0.06, 0.03, X['src'].format(y=last_year), fontsize=11.5, color='#9fb3c8', va='center', wrap=True)
        fig.savefig(out / f'history_{lang}.png', facecolor=NAVY); plt.close(fig)
    json.dump({'day': day, 'records': R, 'today': fc, 'src': 'stations', 'st': {pid: [C[pid].get('name'), C[pid].get('km')] for pid in R}}, open(out / 'history.json', 'w'), default=str)
    print('history', day, R['tashkent'], fc, flush=True)


# ---- «Oy yakuni»
TXM = {'uz': dict(title='{m} yakuni', sub='{m} {y}: odatdagi bilan solishtirish', t='Harorat: me’yordan farq', p='Yog‘in: me’yorning necha foizi',
                  warm='odatdagidan {v}° issiq', cold='odatdagidan {v}° sovuq', ly='o‘tgan yil {m}i: {v}', src='Ma’lumot: ERA5 / Open-Meteo; me’yor — 1991–2020 o‘rtachasi.',
                  avg='O‘zbekiston bo‘yicha'),
       'ru': dict(title='Итоги: {m}', sub='{m} {y}: сравнение с нормой', t='Температура: отклонение от нормы', p='Осадки: процент от нормы',
                  warm='теплее нормы на {v}°', cold='холоднее нормы на {v}°', ly='{m} прошлого года: {v}', src='Данные: ERA5 / Open-Meteo; норма — среднее за 1991–2020.',
                  avg='В среднем по Узбекистану')}


def month_series(p, y, m):
    a = dt.date(y, m, 1); b = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
    vars_ = ['temperature_2m_mean', 'precipitation_sum']
    d = archive(p[3], p[4], a.isoformat(), min(b, dt.date.today() - dt.timedelta(days=1)).isoformat(), vars_)
    tm = {t: v for t, v in zip(d['time'], d['temperature_2m_mean']) if v is not None}; pr = {t: v for t, v in zip(d['time'], d['precipitation_sum']) if v is not None}
    if len(tm) < (b - a).days + 1:  # the archive is a few days behind: the forecast service's past days
        try:
            r = recent(p[3], p[4], 10, vars_)
            for t, v, w in zip(r['time'], r['temperature_2m_mean'], r['precipitation_sum']):
                if a.isoformat() <= t <= b.isoformat() and t not in tm and v is not None: tm[t] = v; pr[t] = w or 0.0
        except Exception as e: print('recent', e)
    return float(np.mean(list(tm.values()))), float(np.sum(list(pr.values()))), len(tm)


def month(out, ym):
    y, m = map(int, ym.split('-')); out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    N = json.load(open(ROOT / 'prob' / 'lfl_norm.json'))['places']
    rows = []
    for p in P:
        n = N.get(p[0]);
        if not n: continue
        sel = [i for i, md in enumerate(n['md']) if md // 100 == m]
        nt = float(np.mean([n['tm'][i] for i in sel])); npr = float(np.sum([n['pr'][i] for i in sel if n['md'][i] != 229]))
        t, pr, nd = month_series(p, y, m); t0, pr0, _ = month_series(p, y - 1, m); time.sleep(2)
        rows.append(dict(id=p[0], uz=p[2], ru=p[1], t=t, dt=t - nt, pr=pr, ppct=100 * pr / npr if npr > 0.5 else None, t_ly=t0, pr_ly=pr0, days=nd))
        print(p[0], round(t, 1), round(t - nt, 1), round(pr, 1), flush=True)
    avg = dict(dt=float(np.mean([r['dt'] for r in rows])), ppct=float(np.mean([r['ppct'] for r in rows if r['ppct'] is not None])),
               t=float(np.mean([r['t'] for r in rows])), t_ly=float(np.mean([r['t_ly'] for r in rows])))
    for lang in ('uz', 'ru'):
        X = TXM[lang]; mn = MON[lang][m - 1]
        fig = plt.figure(figsize=(10.8, 13.5), dpi=100); fig.patch.set_facecolor(NAVY)
        mark(fig, 0.075, 0.955, 54); fig.text(0.13, 0.955, 'osmon', fontsize=24, fontweight='bold', color='white', va='center')
        fig.text(0.06, 0.885, X['title'].format(m=mn), fontsize=50, fontweight='bold', color='white', va='center')
        fig.text(0.06, 0.838, X['sub'].format(m=mn, y=y), fontsize=22, fontweight='bold', color=AMBER, va='center')
        hv = abs(avg['dt']); head = (X['warm'] if avg['dt'] >= 0 else X['cold']).format(v=fmt(hv, lang, False))
        fig.text(0.06, 0.785, f"{X['avg']}: {head}", fontsize=22, fontweight='bold', color='#ff8a75' if avg['dt'] >= 0 else '#8cc4ff', va='center')
        fig.text(0.06, 0.752, X['ly'].format(m=mn.lower() if lang == 'uz' else mn, v=f"{fmt(avg['t_ly'], lang)}° → {fmt(avg['t'], lang)}°"), fontsize=18, color='#c9d6e3', va='center')
        # two columns of bars: temperature anomaly and precipitation %
        rs = sorted(rows, key=lambda r: -r['dt']); n = len(rs)
        ax = fig.add_axes([0.30, 0.10, 0.30, 0.60]); ax2 = fig.add_axes([0.66, 0.10, 0.28, 0.60])
        yy = np.arange(n)[::-1]
        ax.barh(yy, [r['dt'] for r in rs], color=['#e8452c' if r['dt'] >= 0 else '#4ea3ff' for r in rs], height=0.62)
        ax.axvline(0, color='white', lw=1); lim = max(1.5, max(abs(r['dt']) for r in rs) * 1.35); ax.set_xlim(-lim, lim)
        for yv, r in zip(yy, rs): ax.text(r['dt'] + (0.08 if r['dt'] >= 0 else -0.08) * lim, yv, fmt(r['dt'], lang) + '°', color='white', fontsize=13, va='center', ha='left' if r['dt'] >= 0 else 'right', fontweight='bold')
        ax.set_yticks(yy); ax.set_yticklabels([r[lang] for r in rs], color='white', fontsize=14, fontweight='bold'); ax.tick_params(length=0); ax.set_xticks([])
        pp = [r['ppct'] or 0 for r in rs]
        ax2.barh(yy, pp, color=['#2bb3a8' if v >= 100 else '#d9a441' for v in pp], height=0.62); ax2.axvline(100, color='white', lw=1, ls=(0, (3, 3)))
        ax2.set_xlim(0, max(150, max(pp) * 1.25)); ax2.set_yticks([]); ax2.set_xticks([])
        for yv, v in zip(yy, pp): ax2.text(v + 4, yv, f"{v:.0f}%", color='white', fontsize=13, va='center', fontweight='bold')
        for a_ in (ax, ax2):
            a_.set_facecolor((0, 0, 0, 0))
            for s in a_.spines.values(): s.set_visible(False)
        fig.text(0.30, 0.715, X['t'], fontsize=15, fontweight='bold', color='#c9d6e3'); fig.text(0.66, 0.715, X['p'], fontsize=15, fontweight='bold', color='#c9d6e3')
        fig.text(0.06, 0.04, X['src'], fontsize=13, color='#9fb3c8', va='center')
        fig.savefig(out / f'month_{lang}.png', facecolor=NAVY); plt.close(fig)
    json.dump({'month': ym, 'rows': rows, 'avg': avg}, open(out / 'month.json', 'w'))
    print('month', ym, avg, flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'update': update(sys.argv[2])
    elif cmd == 'history': history(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'month': month(sys.argv[2], sys.argv[3])
