"""Air quality over Uzbekistan for the next 72 hours, every 3 hours, as a Full HD video in the Osmon look (the 15-day videos' map).
Data: Copernicus Atmosphere Monitoring Service (CAMS) global forecast (ECMWF), through the Open-Meteo air-quality API: US AQI,
PM2.5, PM10 and dust on a 0.4° grid and at the twelve towns. CAMS runs twice a day, so the grid is fetched at most every 6 hours
(kept in out/air.npz) and every hourly run only moves the 24-hour window.
Since 10.12.2026 the video opens with the OFFICIAL measurements: the air pollution index (ИЗА) of the stations of Uzhydromet
(monitoring.meteo.uz, ~60 stations, once a day), city by city, then the 72-hour CAMS forecast.
Usage: python tools/air_video.py out ru,uz [previous_air.npz]  →  out/aqi_{lang}.mp4, out/air.npz, out/stations.json, out/meta.json"""
import sys as _s, pathlib as _p; _s.path.insert(0, str(_p.Path(__file__).resolve().parents[1] / 'tools')); import geoframe; geoframe.install()  # lat/lon labels outside every map
import sys, os, json, time, math, pathlib, shutil, subprocess, tempfile, datetime as dt, multiprocessing as mp
import numpy as np, requests
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import FancyBboxPatch, Rectangle
import matplotlib.patheffects as pe
from scipy.ndimage import zoom, gaussian_filter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import prob15_video as PV

W, H, DPI = PV.W, PV.H, PV.DPI
MAP = [0.012, 0.035, 0.70, 0.855]; LA0, LA1 = 36.9, 45.9; LC = 64.4  # Uzbekistan large on the left; the towns' list on the right (no chart under the map)
COSL = math.cos(math.radians((LA0 + LA1) / 2)); SPAN = (LA1 - LA0) / COSL * (MAP[2] * W) / (MAP[3] * H); EXT = (LC - SPAN / 2, LC + SPAN / 2)
LATS = np.round(np.arange(35.25, 47.76, 0.75), 2); LONS = np.round(np.arange(50.25, 80.26, 0.75), 2)  # 0.75°: ~480 points, fetched in ~2 minutes (CAMS itself is 0.4°)
API = 'https://air-quality-api.open-meteo.com/v1/air-quality'
VARS = ['us_aqi', 'pm2_5', 'pm10', 'dust']
# the US AQI colours, softened: good, moderate, unhealthy for sensitive groups, unhealthy, very unhealthy, hazardous
AST = np.array([0, 35, 50, 75, 100, 150, 200, 300, 400], float)
ACL = np.array([matplotlib.colors.to_rgb(c) for c in ['#38b26a', '#7fc65a', '#c8d84a', '#f3d23f', '#f5a63a', '#ec6634', '#d6303c', '#8e3b9c', '#6b1532']])
CATS = [(0, 50, '#5cbf63'), (51, 100, '#f2d23f'), (101, 150, '#f5933a'), (151, 200, '#e0463b'), (201, 300, '#8e3b9c'), (301, 500, '#6b1532')]
TX = {'ru': dict(title='Качество воздуха · 72 часа', tz='по Ташкенту', src='CAMS (Copernicus, ECMWF) · индекс US AQI', cats=['хорошо', 'умеренно', 'вредно чувствит.', 'вредно', 'очень вредно', 'опасно'],
                 leg='индекс качества воздуха (AQI)', chart='{n}: индекс качества воздуха каждые 3 часа', wd=['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'], dust='пыль',
                 intro1='Качество воздуха', intro2='измерения Узгидромета и прогноз на 72 часа', end1='Воздух в вашем городе', end2='в Telegram-боте @ObHavo_ECMWF_bot'),
      'uz': dict(title='Havo sifati · 72 soat', tz='Toshkent vaqti', src='CAMS (Copernicus, ECMWF) · US AQI indeksi', cats=['yaxshi', 'o‘rtacha', 'sezgirlarga zararli', 'zararli', 'juda zararli', 'xavfli'],
                 leg='havo sifati indeksi (AQI)', chart='{n}: har 3 soatda havo sifati indeksi', wd=['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], dust='chang',
                 intro1='Havo sifati', intro2='O‘zgidromet o‘lchovlari va 72 soatlik prognoz', end1='Shahringizdagi havo', end2='Telegram-botda: @ObHavo_ECMWF_bot')}
CTX = {}
# the official air pollution index (ИЗА) of Uzhydromet: < 5 low, 5–7 raised, 7–14 high, ≥ 14 very high
IZA = [(0, 5, '#38cf71'), (5, 7, '#f2d23f'), (7, 14, '#f5933a'), (14, 999, '#e0463b')]
IX = {'ru': dict(title='Качество воздуха · измерения Узгидромета', cats=['низкий', 'повышенный', 'высокий', 'очень высокий'], leg='индекс загрязнения атмосферы (ИЗА)',
                 rank='Города: индекс загрязнения (ИЗА), выше — грязнее', when='измерения', src='Узгидромет (monitoring.meteo.uz) · ИЗА по 5 веществам', fc='Прогноз на 72 часа · CAMS'),
      'uz': dict(title='Havo sifati · O‘zgidromet o‘lchovlari', cats=['past', 'ko‘tarilgan', 'yuqori', 'juda yuqori'], leg='atmosfera ifloslanish indeksi (IZA)',
                 rank='Shaharlar: ifloslanish indeksi (IZA), balandroq — iflosroq', when='o‘lchov', src='O‘zgidromet (monitoring.meteo.uz) · 5 modda bo‘yicha IZA', fc='72 soatlik prognoz · CAMS')}


def icat(v):
    return next((k for k, (a, b, _) in enumerate(IZA) if v < b), len(IZA) - 1)


def num(x):
    try: return float(str(x).replace(',', '.'))
    except Exception: return None


def fetch_stations():
    """The stations of Uzhydromet with a fresh index (the last 3 days): [{lat, lon, iza, date, uz, ru, region_uz, region_ru}]; [] when the site does not answer."""
    import matplotlib.path as mpath
    try:
        r = requests.get('https://monitoring.meteo.uz/ru/api/maps', timeout=60, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'}); r.raise_for_status()
        st = [x for g in r.json().get('data', []) for x in (g.get('stations') or [])]
    except Exception as e:
        print('uzhydromet', e, flush=True); return []
    GA = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; A1, A2 = GA['adm1'], GA['adm2']
    P2 = [[mpath.Path(np.asarray(ring)) for ring in a['r']] for a in A2]; P1 = [[mpath.Path(np.asarray(ring)) for ring in a['r']] for a in A1]
    today = dt.date.today(); out = []
    for x in st:
        v, la, lo = num(x.get('Si')), num(x.get('lat')), num(x.get('lon'))
        try: d = dt.datetime.strptime(x.get('date', ''), '%d.%m.%Y').date()
        except Exception: continue
        if v is None or la is None or lo is None or (today - d).days > 3: continue
        k = next((i for i, rings in enumerate(P2) if any(pp.contains_point((lo, la)) for pp in rings)), None)
        if k is None: continue
        a2 = A2[k]; inn = [i for i, rings in enumerate(P1) if any(pp.contains_point((lo, la)) for pp in rings)]; k1 = min(inn, key=lambda i: len(A1[i]['r'][0])) if inn else a2.get('p'); a1 = A1[k1] if k1 is not None and k1 < len(A1) else None
        nm = lambda n, L: n['name'][L].replace(' tumani', '').replace(' shahri', '').replace(' р-н', '').replace('г. ', '')
        city = a1 is not None and a1['name']['ru'] in ('Ташкент', 'г. Ташкент')  # the districts of Tashkent city are one town
        out.append(dict(lat=la, lon=lo, iza=v, date=d.isoformat(), uz='Toshkent' if city else nm(a2, 'uz'), ru='Ташкент' if city else nm(a2, 'ru'), region_uz=a1['name']['uz'] if a1 else '', region_ru=a1['name']['ru'] if a1 else '',
                        no2=num(x.get('NO2')), so2=num(x.get('SO2')), co=num(x.get('CO')), pm25=num(x.get('PM2.5')), pm10=num(x.get('PM10'))))
    print('uzhydromet stations', len(out), 'of', len(st), flush=True)
    return out


def cities_of(S):
    """The stations grouped by town (the district): the highest index of the town, sorted, the dirtiest first."""
    C = {}
    for x in S:
        c = C.setdefault(x['uz'], dict(uz=x['uz'], ru=x['ru'], iza=0, n=0, lat=x['lat'], lon=x['lon'], region_uz=x['region_uz'], region_ru=x['region_ru'], date=x['date']))
        c['n'] += 1
        if x['iza'] >= c['iza']: c.update(iza=x['iza'], lat=x['lat'], lon=x['lon'])
    return sorted(C.values(), key=lambda c: -c['iza'])


def acol(v):
    return np.stack([np.interp(np.nan_to_num(v, nan=0), AST, ACL[:, k]) for k in range(3)], -1)


def cat(v):
    return next((k for k, (a, b, _) in enumerate(CATS) if v <= b), len(CATS) - 1)


def fetch_points(lats, lons, hours=72):
    """The CAMS forecast at many points, ~100 a request (the API's rate limit respected); → {var: (points, hours)}, times."""
    out = {v: [] for v in VARS}; times = None
    B = 50
    for i in range(0, len(lats), B):
        r = None
        for tr in range(8):  # a slow answer or the rate limit: wait and ask again
            try:
                r = requests.get(API, params=dict(latitude=','.join(f'{x:.2f}' for x in lats[i:i + B]), longitude=','.join(f'{x:.2f}' for x in lons[i:i + B]),
                                                  hourly=','.join(VARS), forecast_hours=hours, past_hours=1, timezone='GMT', domains='cams_global'), timeout=240)
                if r.status_code == 200: break
                print('air api', r.status_code, r.text[:120], flush=True)
            except Exception as e: print('air api', e, flush=True)
            time.sleep(65 if r is not None and r.status_code == 429 else 20)
        if r is None or r.status_code != 200: raise RuntimeError('air api failed')
        J = r.json(); J = J if isinstance(J, list) else [J]
        for j in J:
            times = times or j['hourly']['time']
            for v in VARS: out[v].append([np.nan if x is None else x for x in j['hourly'][v]])
        time.sleep(3)
    return {v: np.array(a, np.float32) for v, a in out.items()}, times


def get_data(prev):
    if prev and pathlib.Path(prev).exists():
        z = np.load(prev, allow_pickle=True)
        same = z['g_us_aqi'].shape[:2] == (len(LATS), len(LONS))  # the grid of the last fetch is the same as now
        if same and time.time() - float(z['fetched']) < 6 * 3600: print('grid from the last fetch', flush=True); return {k: z[k] for k in z.files}
    gl, go = np.meshgrid(LATS, LONS, indexing='ij'); t0 = time.time()
    G, times = fetch_points(gl.ravel(), go.ravel())
    T, _ = fetch_points(np.array([t[2] for t in PV.TOWNS]), np.array([t[3] for t in PV.TOWNS]))
    D = {f'g_{v}': G[v].reshape(len(LATS), len(LONS), -1) for v in VARS}
    D.update({f't_{v}': T[v] for v in VARS}); D['times'] = np.array(times); D['fetched'] = np.array(time.time())
    print('fetched', len(gl.ravel()), 'points in', round(time.time() - t0), 's', flush=True)
    return D


def aqi_legend(fig, X):
    """the legend band under the map: the title, six equal boxes in the map's colours with their names inside, the class edges under the joints, the dust swatch at the end"""
    x0, w, y, h = 0.20, 0.66, 0.158, 0.026; bw = w / len(CATS)
    fig.text(0.016, y + h / 2, X['leg'], fontsize=13, fontweight='bold', color=PV.INK, va='center')
    for k, ((a, b, col), nm) in enumerate(zip(CATS, X['cats'])):
        fig.patches.append(Rectangle((x0 + k * bw + 0.0008, y), bw - 0.0016, h, transform=fig.transFigure, fc=col, ec='none', alpha=0.92))
        fig.text(x0 + (k + 0.5) * bw, y + h / 2, nm, fontsize=10.5, fontweight='semibold', color=PV.INK if k == 1 else 'white', ha='center', va='center')
    for k, v in enumerate([0, 50, 100, 150, 200, 300, 500]): fig.text(x0 + k * bw, y - 0.005, str(v), fontsize=10.5, color=PV.MUTED, ha='center', va='top')
    with matplotlib.rc_context({'hatch.color': '#8a6d3b', 'hatch.linewidth': 0.8}):
        fig.patches.append(FancyBboxPatch((x0 + w + 0.02, y), 0.022, h, boxstyle='round,pad=0,rounding_size=0.003', transform=fig.transFigure, fc='#f3ead8', ec='#cfc5b4', hatch='....', lw=0.6))
    fig.text(x0 + w + 0.046, y + h / 2, X['dust'], fontsize=11, color=PV.MUTED, va='center')


def draw(job):
    lang, i = job; C = CTX; fr = C['frames'][lang][i]; X = TX[lang]
    if fr.get('mode') == 'obs': return draw_obs(lang, i, fr)
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor('white')
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True  # a clean map, no degree labels (they took the room of the list)
    for r in C['sea']: ax.fill(r[:, 0], r[:, 1], fc=PV.SEA, ec='#b9cfe3', lw=0.6, zorder=0.5)
    if C['relief'] is not None: ax.imshow(C['relief'], extent=(EXT[0], EXT[1], LA0, LA1), origin='upper', interpolation='bilinear', aspect='auto', zorder=0.6)
    a_in = fr.get('fade', 1.0)
    img = np.dstack([acol(fr['A']), np.full(fr['A'].shape, 0.72 * a_in)]).astype(np.float32)
    ax.imshow(img, extent=(C['lon'][0], C['lon'][-1], C['lat'][0], C['lat'][-1]), origin='lower', interpolation='bicubic', aspect='auto', zorder=2)
    cs = ax.contour(C['lon'], C['lat'], fr['A'], levels=[50, 100, 150, 200, 300], colors=['#2b3440'], linewidths=0.6, alpha=0.35 * a_in, zorder=2.1)
    if fr['Du'].max() >= 150:  # a lot of dust: fine dots, like on a weather chart
        with matplotlib.rc_context({'hatch.color': '#8a6d3b', 'hatch.linewidth': 0.8}):
            ax.contourf(C['lon'], C['lat'], fr['Du'], levels=[150, 1e5], colors='none', hatches=['....'], zorder=2.2)
    ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL)
    for rings, col, lw, z in C['borders']: ax.add_collection(LineCollection(rings, colors=col, linewidths=lw, zorder=z, capstyle='round', joinstyle='round'))
    L = 0 if lang == 'ru' else 1
    items = [(tw[3], tw[2], tw[L], 16 if tw[0] == 'Ташкент' else 13, tw[0] == 'Ташкент', PV.OFF.get(tw[0], (24, 0, 'left', 'center'))) for tw, (aq, pm, du) in zip(PV.TOWNS, fr['towns'])]
    offs = PV.place(ax, items, fig)
    for tw, (aq, pm, du), (dx, dy, ha, va), it in zip(PV.TOWNS, fr['towns'], offs, items):
        main = it[4]
        ax.annotate(f'{aq:.0f}', (tw[3], tw[2]), ha='center', va='center', fontsize=14 if main else 11, fontweight='bold', color='white' if cat(aq) != 1 else PV.INK, zorder=8.5,
                    bbox=dict(boxstyle='circle,pad=0.42' if main else 'circle,pad=0.36', fc=CATS[cat(aq)][2], ec=PV.ORANGE if main else 'white', lw=3 if main else 2))
        ax.annotate(it[2], (tw[3], tw[2]), xytext=(dx, dy), textcoords='offset pixels', ha=ha, va=va, fontsize=it[3], fontweight='semibold', color='#26364d', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.3,rounding_size=0.7', fc='#ffffffd9', ec='none'))
    ax.text(0.005, 0.01, X['src'], transform=ax.transAxes, ha='left', va='bottom', fontsize=10, color=PV.FAINT, zorder=9)
    ax.text(0.995, 0.01, '@osmon_obhavo · @ObHavo_ECMWF_bot', transform=ax.transAxes, ha='right', va='bottom', fontsize=11, color='#5b6b7e', zorder=9, bbox=dict(boxstyle='round,pad=0.3', fc='#ffffffcc', ec='none'))
    head(fig, IX[lang]['fc'] if CTX.get('towns_obs') else X['title'], None, '', fr['prog'])
    corner_time(ax, fr['when'], X['tz'])
    legend_box(fig, X['leg'], [(col, f'{nm} · {a}–{b}' if b < 500 else f'{nm} · {a}+') for (a, b, col), nm in zip(CATS, X['cats'])] + [('#f3ead8', X['dust'])], hatch_last=True)
    rows = [(PV.TOWNS[k][L], fr['towns'][k][0], f"{fr['towns'][k][0]:.0f}", CATS[cat(fr['towns'][k][0])][2], PV.TOWNS[k][0] == 'Ташкент') for k in C['tord']]  # a fixed order (the worst over the 72 hours first): the values change, the rows stay
    side_list(fig, {'ru': 'Города · индекс AQI', 'uz': 'Shaharlar · AQI indeksi'}[lang], {'ru': 'выше — хуже · обновляется каждый час', 'uz': 'balandroq — yomonroq · har soatda'}[lang], rows, 150)
    if fr.get('card') == 'intro':
        a = fr['a']; fig.patches.append(Rectangle((0, 0), 1, 0.903, transform=fig.transFigure, fc='white', alpha=0.9 * a, ec='none', zorder=30))
        fig.text(0.5, 0.64, 'osmon', fontsize=44, fontweight='bold', color=PV.NAVY, ha='center', va='center', alpha=a, zorder=31)
        if a > 0.5: PV.mark(fig, 0.5, 0.78, 105, ink=PV.NAVY, rings=(20, 32, 44), zorder=31)
        fig.text(0.5, 0.56, X['intro1'], fontsize=40, fontweight='bold', color=PV.INK, ha='center', va='center', alpha=a, zorder=31)
        fig.text(0.5, 0.49, X['intro2'], fontsize=26, color=PV.MUTED, ha='center', va='center', alpha=a, zorder=31)
    if fr.get('card') == 'end':
        fig.patches.append(Rectangle((0, 0), 1, 0.903, transform=fig.transFigure, fc='white', alpha=0.94, ec='none', zorder=30))
        fig.text(0.5, 0.62, 'osmon', fontsize=44, fontweight='bold', color=PV.NAVY, ha='center', va='center', zorder=31)
        PV.mark(fig, 0.5, 0.76, 105, ink=PV.NAVY, rings=(20, 32, 44), zorder=31)
        fig.text(0.5, 0.54, X['end1'], fontsize=30, fontweight='bold', color=PV.INK, ha='center', va='center', zorder=31)
        fig.text(0.5, 0.47, X['end2'], fontsize=26, color=PV.MUTED, ha='center', va='center', zorder=31)
    fig.savefig(pathlib.Path(C['dir'][lang]) / f'{i:04d}.png', dpi=DPI, facecolor='white'); plt.close(fig)


def corner_time(ax, when, sub):
    """the time inside the map, in its top-right corner"""
    ax.text(0.985, 0.975, when, transform=ax.transAxes, ha='right', va='top', fontsize=22, fontweight='bold', color='#d9531e', zorder=20,
            bbox=dict(boxstyle='round,pad=0.4,rounding_size=0.6', fc='#ffffffee', ec='#14233a1f', lw=1))
    if sub: ax.text(0.985, 0.905, sub, transform=ax.transAxes, ha='right', va='top', fontsize=12.5, color='#5b6b7e', zorder=20)


def legend_box(fig, title, items, hatch_last=False):
    """the legend on the left, inside the map's lower corner: a title and one row per class (a colour, its name and range)"""
    n = len(items); x, y0, rh = 0.026, 0.052, 0.034; h = rh * n + 0.05
    fig.patches.append(FancyBboxPatch((x - 0.008, y0 - 0.012), 0.205, h, boxstyle='round,pad=0,rounding_size=0.006', transform=fig.transFigure, fc='#ffffffee', ec='#14233a1f', lw=1, zorder=10))
    fig.text(x, y0 + rh * n + 0.012, title, fontsize=12.5, fontweight='bold', color=PV.INK, va='bottom', zorder=11)
    for k, (col, lab) in enumerate(items):
        yy = y0 + rh * (n - 1 - k); hatch = hatch_last and k == n - 1
        with matplotlib.rc_context({'hatch.color': '#8a6d3b', 'hatch.linewidth': 0.8}):
            fig.patches.append(FancyBboxPatch((x, yy + 0.004), 0.024, 0.022, boxstyle='round,pad=0,rounding_size=0.003', transform=fig.transFigure, fc=col, ec='#cfc5b4' if hatch else 'none', hatch='....' if hatch else None, lw=0.6, zorder=11))
        fig.text(x + 0.032, yy + 0.015, lab, fontsize=11.5, color=PV.INK, va='center', zorder=11)


def side_list(fig, title, sub, rows, vmax):
    """the right panel: one row per town — the name, a bar in the class colour, the value"""
    x0, x1, top = 0.728, 0.985, 0.875; n = max(len(rows), 1); rh = min(0.052, 0.80 / n)
    fig.text(x0, top, title, fontsize=15, fontweight='bold', color=PV.INK, va='center')
    if sub: fig.text(x0, top - 0.03, sub, fontsize=11.5, color=PV.MUTED, va='center')
    y = top - 0.075
    for name, val, txt, col, hl in rows:
        if hl: fig.patches.append(FancyBboxPatch((x0 - 0.006, y - rh * 0.42), x1 - x0 + 0.012, rh * 0.84, boxstyle='round,pad=0,rounding_size=0.004', transform=fig.transFigure, fc='#fff3e8', ec='none', zorder=0.5))
        fig.text(x0, y, name, fontsize=13 if hl else 12.5, fontweight='bold' if hl else 'semibold', color=PV.INK, va='center')
        bx0, bw = x0 + 0.098, 0.115; w = bw * min(1.0, max(val, 0) / vmax)
        fig.patches.append(Rectangle((bx0, y - 0.008), bw, 0.016, transform=fig.transFigure, fc='#eef1f5', ec='none'))
        fig.patches.append(Rectangle((bx0, y - 0.008), max(w, 0.002), 0.016, transform=fig.transFigure, fc=col, ec='none'))
        fig.text(x1, y, txt, fontsize=13, fontweight='bold', color=PV.INK, ha='right', va='center')
        y -= rh


def head(fig, title, when, sub, prog):
    fig.patches.append(Rectangle((0, 0.906), 1, 0.094, transform=fig.transFigure, fc=PV.NAVY, ec='none', zorder=-1))
    PV.mark(fig, 0.016 + 22 / 1920, 0.953, 44, ink='#ffffff', rings=(20, 32, 44))
    fig.text(0.016 + 50 / 1920, 0.953, 'osmon', fontsize=22, fontweight='bold', color='#ffffff', va='center')
    fig.text(0.12, 0.953, title, fontsize=22, fontweight='bold', color='white', va='center')
    if sub: fig.text(0.984, 0.953, sub, fontsize=14, color='#a9bdd6', ha='right', va='center')
    fig.patches.append(Rectangle((0, 0.903), 1, 0.004, transform=fig.transFigure, fc='#2c3e57', ec='none', zorder=0))
    fig.patches.append(Rectangle((0, 0.903), prog, 0.004, transform=fig.transFigure, fc=PV.ORANGE, ec='none', zorder=0.1))


def draw_obs(lang, i, fr):
    """The official part: the stations of Uzhydromet on the map (their index in a circle, by town), the towns ranked below."""
    C = CTX; X = IX[lang]; L = 'ru' if lang == 'ru' else 'uz'
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor('white')
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True  # a clean map, no degree labels (they took the room of the list)
    for r in C['sea']: ax.fill(r[:, 0], r[:, 1], fc=PV.SEA, ec='#b9cfe3', lw=0.6, zorder=0.5)
    if C['relief'] is not None: ax.imshow(C['relief'], extent=(EXT[0], EXT[1], LA0, LA1), origin='upper', interpolation='bilinear', aspect='auto', zorder=0.6)
    for rings, col, lw, z in C['borders']: ax.add_collection(LineCollection(rings, colors=col, linewidths=lw, zorder=z, capstyle='round', joinstyle='round'))
    T = C['towns_obs']; shown = fr['shown']
    for k, c in enumerate(T[:shown]):
        col = IZA[icat(c['iza'])][2]; big = k < 3
        ax.annotate(f"{c['iza']:.1f}".replace('.', ',' if lang == 'ru' else '.'), (c['lon'], c['lat']), ha='center', va='center', fontsize=12 if big else 10, fontweight='bold', color='white' if icat(c['iza']) != 1 else PV.INK, zorder=8.5,
                    bbox=dict(boxstyle='circle,pad=0.38', fc=col, ec=PV.ORANGE if k == shown - 1 and fr.get('pop') else 'white', lw=3 if k == shown - 1 and fr.get('pop') else 1.8))
    items = [(c['lon'], c['lat'], c[L], 13.5 if k < 3 else 11.5, k < 3, (22, 0, 'left', 'center')) for k, c in enumerate(T[:shown])]
    offs = PV.place(ax, items, fig) if items else []
    for c, (dx, dy, ha, va), it in zip(T[:shown], offs, items):
        ax.annotate(it[2], (c['lon'], c['lat']), xytext=(dx, dy), textcoords='offset pixels', ha=ha, va=va, fontsize=it[3], fontweight='bold' if it[4] else 'semibold', color='#1f2933', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.25,rounding_size=0.6', fc='#f1f3f5', ec='none', alpha=0.78))
    ax.text(0.005, 0.01, X['src'], transform=ax.transAxes, ha='left', va='bottom', fontsize=10, color=PV.FAINT, zorder=9)
    ax.text(0.995, 0.01, '@osmon_obhavo · @ObHavo_ECMWF_bot', transform=ax.transAxes, ha='right', va='bottom', fontsize=11, color='#5b6b7e', zorder=9, bbox=dict(boxstyle='round,pad=0.3', fc='#ffffffcc', ec='none'))
    d = dt.date.fromisoformat(C['obs_date']); head(fig, X['title'], None, f"{len(C['stations'])} · {'станций' if lang == 'ru' else 'stansiya'}", fr['prog'])
    corner_time(ax, f"{X['when']}: {d:%d.%m.%Y}", '')
    legend_box(fig, 'IZA' if lang != 'ru' else 'ИЗА', [(col, f'{nm} < {b}' if a == 0 else f'{nm} {a}–{b}' if b < 999 else f'{nm} ≥ {a}') for (a, b, col), nm in zip(IZA, X['cats'])])
    R = T[:16]; f1 = (lambda v: f'{v:.1f}'.replace('.', ',')) if lang == 'ru' else (lambda v: f'{v:.1f}')
    side_list(fig, X['rank'].split(':')[0], X['rank'].split(':', 1)[1].strip() if ':' in X['rank'] else '', [(c[L], c['iza'] * fr.get('grow', 1.0), f1(c['iza'] * fr.get('grow', 1.0)), IZA[icat(c['iza'])][2], c['ru'] == 'Ташкент') for c in R[:fr['shown']]], max(7.0, max([c['iza'] for c in R] or [1])))
    fig.savefig(pathlib.Path(C['dir'][lang]) / f'{i:04d}.png', dpi=DPI, facecolor='white'); plt.close(fig)


def encode(lang, out):
    fd = pathlib.Path(CTX['dir'][lang]); F = CTX['frames'][lang]
    (fd / 'list.txt').write_text(''.join(f"file '{i:04d}.png'\nduration {fr['d']}\n" for i, fr in enumerate(F)) + f"file '{len(F) - 1:04d}.png'\n")
    dst = pathlib.Path(out) / f'aqi_{lang}.mp4'; tmp = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(fd / 'list.txt'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a',
                    '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '20', '-maxrate', '2500k', '-bufsize', '5000k', '-preset', 'slow', '-tune', 'animation',
                    '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(dst); shutil.rmtree(fd); return f'{dst} {dst.stat().st_size // 1024} KB'


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); langs = (sys.argv[2] if len(sys.argv) > 2 else 'ru,uz').split(',')
    D = get_data(sys.argv[3] if len(sys.argv) > 3 else None)
    S = fetch_stations(); T = cities_of(S)
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), source='monitoring.meteo.uz', stations=S, towns=T), open(out / 'stations.json', 'w'), ensure_ascii=False)
    np.savez_compressed(out / 'air.npz', **D)
    times = [dt.datetime.fromisoformat(str(t)) for t in D['times']]; now = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    k0 = next((k for k, t in enumerate(times) if t >= now), 0); idx = list(range(k0, min(k0 + 73, len(times)), 3))  # 72 hours, a step of 3 hours
    UP = 6; lat = np.linspace(LATS[0], LATS[-1], len(LATS) * UP); lon = np.linspace(LONS[0], LONS[-1], len(LONS) * UP)
    up = lambda a: gaussian_filter(zoom(np.nan_to_num(a, nan=np.nanmean(a) if np.isfinite(a).any() else 0), UP, order=3), 2.0)
    Ag = {k: np.clip(up(D['g_us_aqi'][..., k]), 0, 500) for k in idx}; Dg = {k: np.clip(up(D['g_dust'][..., k]), 0, None) for k in idx}
    tw = lambda v, k: [float(np.nan_to_num(x)) for x in D[f't_{v}'][:, k]]
    WAT = json.load(open(ROOT / 'prob' / 'geo_water.json')); G = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']; GA = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']
    borders = [([np.asarray(r) for k, c in G.items() if k != 'UZ' for r in c['rings']], '#a3acb6', 1.0, 3), ([np.asarray(r) for a in GA['adm1'] for r in a['r']], '#b7c0ca', 0.8, 3.05),
               ([np.asarray(r) for r in G['UZ']['rings']], '#1c2633', 2.6, 3.3)]
    loc = lambda t: t + dt.timedelta(hours=5)
    CTX.update(sea=[np.asarray(r) for r in WAT['ocean']] + [np.asarray(l_['r']) for l_ in WAT['lakes']], borders=borders, lat=lat, lon=lon,
               relief=PV.relief_layer(EXT[0], EXT[1], LA0, LA1), tash=np.array([float(np.nan_to_num(D['t_us_aqi'][0, k])) for k in idx]),
               hl=[f"{loc(times[k]):%d.%m %H}:00" if n_ % 4 == 0 else '' for n_, k in enumerate(idx)], tord=[int(k) for k in np.argsort([-float(np.nanmean(D['t_us_aqi'][n_, idx])) for n_ in range(len(PV.TOWNS))])], frames={}, dir={}, stations=S, towns_obs=T, obs_date=max([x['date'] for x in S] or [dt.date.today().isoformat()]))
    N = 6  # in-between frames per 3-hour step (72 hours: 24 steps)
    for lang in langs:
        X = TX[lang]; F = []
        for n_, k in enumerate(idx):
            j = idx[min(n_ + 1, len(idx) - 1)]
            for q in range(N if n_ < len(idx) - 1 else 1):
                a = q / N; A = (1 - a) * Ag[k] + a * Ag[j]; Du = (1 - a) * Dg[k] + a * Dg[j]
                towns = [((1 - a) * x + a * y, (1 - a) * p + a * p2, d) for x, y, p, p2, d in zip(tw('us_aqi', k), tw('us_aqi', j), tw('pm2_5', k), tw('pm2_5', j), tw('dust', k))]
                t = loc(times[k])
                F.append(dict(A=A, Du=Du, towns=towns, s=n_, when=f"{X['wd'][t.weekday()]} {t:%d.%m} · {t:%H}:00", prog=(n_ + a) / max(1, len(idx) - 1), d=1.0 / N))
        F[-1] = dict(F[-1], d=1.5)
        intro = [dict(F[0], card='intro', a=1.0, fade=0.0, d=1.4)] + [dict(F[0], card='intro', a=float(a_), fade=float(1 - a_), d=0.07) for a_ in np.linspace(1, 0, 9)[1:]]
        OB = []
        if T:  # the official part: the towns appear one by one (the dirtiest first), the bars grow, then a pause
            n = len(T); step = min(0.18, 3.6 / n)
            OB += [dict(mode='obs', shown=0, grow=0.0, prog=0.0, d=0.6)]
            OB += [dict(mode='obs', shown=k + 1, pop=True, grow=(k + 1) / n, prog=0.5 * (k + 1) / n, d=step) for k in range(n)]
            OB += [dict(mode='obs', shown=n, grow=1.0, prog=0.5, d=4.0)]
        F = [dict(f, prog=(0.5 + 0.5 * f['prog']) if T else f['prog']) for f in F]
        CTX['frames'][lang] = intro + OB + F + [dict(F[-1], card='end', d=3.0)]; CTX['dir'][lang] = tempfile.mkdtemp()
    jobs = [(l, i) for l in langs for i in range(len(CTX['frames'][l]))]
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        list(pool.imap_unordered(draw, jobs, chunksize=4))
        for l in langs: print(pool.apply(encode, (l, str(out))), flush=True)
    fc = []  # the 72 hours in numbers: the worst hour of each town (the channel's text)
    for n_, tw in enumerate(PV.TOWNS):
        ser = [float(np.nan_to_num(D['t_us_aqi'][n_, k])) for k in idx]; j = int(np.argmax(ser)); pm = [float(np.nan_to_num(D['t_pm2_5'][n_, k])) for k in idx]
        fc.append(dict(ru=tw[0], uz=tw[1], max=round(ser[j]), at=f"{loc(times[idx[j]]):%Y-%m-%dT%H:00}", cat=cat(ser[j]), pm25=round(pm[j]), mean=round(float(np.mean(ser)))))
    fc.sort(key=lambda x: -x['max'])
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), hours=72, first=str(times[idx[0]]), last=str(times[idx[-1]]), fetched=float(D['fetched']), obs_date=CTX['obs_date'], stations=len(S), towns=len(T), fc=fc), open(out / 'meta.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
