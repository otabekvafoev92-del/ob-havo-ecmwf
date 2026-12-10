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
MAP = [0.012, 0.035, 0.70, 0.855]; LA0, LA1 = 36.7, 46.0; LC = 64.9  # Uzbekistan large on the left; the towns' list on the right (no chart under the map)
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
                 rank='Области: индекс загрязнения (ИЗА), выше — грязнее', note='Вчерашние измерения станций Узгидромета.\nИндекс загрязнения атмосферы (ИЗА):\nчем больше число, тем грязнее воздух.', fnote='Прогноз CAMS: индекс качества воздуха (AQI).\n0–50 — хорошо, 51–100 — умеренно,\nвыше 100 — вредно для здоровья.', reg='Области · AQI', regsub='выше — хуже · меняется по часам', when='измерения', src='Узгидромет (monitoring.meteo.uz) · ИЗА по 5 веществам', fc='Прогноз на 72 часа · CAMS'),
      'uz': dict(title='Havo sifati · O‘zgidromet o‘lchovlari', cats=['past', 'ko‘tarilgan', 'yuqori', 'juda yuqori'], leg='atmosfera ifloslanish indeksi (IZA)',
                 rank='Viloyatlar: ifloslanish indeksi (IZA), balandroq — iflosroq', note='Kechagi O‘zgidromet stansiyalari o‘lchovlari.\nAtmosfera ifloslanish indeksi (IZA):\nson qancha katta bo‘lsa, havo shuncha iflos.', fnote='CAMS prognozi: havo sifati indeksi (AQI).\n0–50 — yaxshi, 51–100 — o‘rtacha,\n100 dan yuqori — sog‘liq uchun zararli.', reg='Viloyatlar · AQI', regsub='balandroq — yomonroq · har soatda', when='o‘lchov', src='O‘zgidromet (monitoring.meteo.uz) · 5 modda bo‘yicha IZA', fc='72 soatlik prognoz · CAMS')}


# the 14 regions: ru (as in geo_admin), uz, ru for the list, lon, lat of the centre (the capital), the label: dx, dy (pixels), ha, va
REG14 = [('Каракалпакстан', 'Qoraqalpog‘iston', 'Каракалпакстан', 59.60, 42.46, 0, 26, 'center', 'bottom'), ('Хорезм', 'Xorazm', 'Хорезм', 60.63, 41.55, -24, 0, 'right', 'center'),
         ('Бухара', 'Buxoro', 'Бухара', 64.42, 39.77, -24, 0, 'right', 'center'), ('Навои', 'Navoiy', 'Навои', 65.38, 40.10, 0, 26, 'center', 'bottom'),
         ('Самарканд', 'Samarqand', 'Самарканд', 66.96, 39.65, 0, -26, 'center', 'top'), ('Кашкадарья', 'Qashqadaryo', 'Кашкадарья', 65.79, 38.86, -24, 0, 'right', 'center'),
         ('Сурхандарья', 'Surxondaryo', 'Сурхандарья', 67.28, 37.22, 24, 0, 'left', 'center'), ('Джизак', 'Jizzax', 'Джизак', 67.84, 40.12, 0, -26, 'center', 'top'),
         ('Сырдарья', 'Sirdaryo', 'Сырдарья', 68.78, 40.49, -24, -4, 'right', 'center'), ('Ташкент', 'Toshkent sh.', 'г. Ташкент', 69.28, 41.31, -24, 6, 'right', 'center'),
         ('Ташкентская', 'Toshkent vil.', 'Ташкентская обл.', 70.14, 41.02, 18, -16, 'left', 'top'), ('Наманган', 'Namangan', 'Наманган', 71.67, 41.00, 0, 26, 'center', 'bottom'),
         ('Андижан', 'Andijon', 'Андижан', 72.34, 40.78, 24, 0, 'left', 'center'), ('Фергана', 'Farg‘ona', 'Фергана', 71.78, 40.38, -20, -16, 'right', 'top')]


def reg_of(ru):
    """the index in REG14 of a region named as in geo_admin"""
    if ru in ('Ташкент', 'г. Ташкент'): return 9
    if ru.startswith('Ташкентская'): return 10
    return next((k for k, r in enumerate(REG14) if k not in (9, 10) and r[0][:5] in ru), None)  # «Бухарская обл.», «Республика Каракалпакстан»


def regions_of(S):
    """the stations by region: the highest index of the region (its dirtiest place) and how many stations; None where there is none"""
    out = []
    for k, r in enumerate(REG14):
        xs = [x for x in S if reg_of(x['region_ru']) == k]
        out.append(dict(uz=r[1], ru=r[2], lon=r[3], lat=r[4], iza=max(x['iza'] for x in xs) if xs else None, n=len(xs), at_uz=max(xs, key=lambda x: x['iza'])['uz'] if xs else '', at_ru=max(xs, key=lambda x: x['iza'])['ru'] if xs else ''))
    return out


def sample(A, lo, la):
    """the value of a field on the CTX grid (lat, lon ascending) at a point, bilinear"""
    from scipy.ndimage import map_coordinates as mc
    lat, lon = CTX['lat'], CTX['lon']; return float(mc(A, [[(la - lat[0]) / (lat[1] - lat[0])], [(lo - lon[0]) / (lon[1] - lon[0])]], order=1, mode='nearest')[0])


def place_regions(fig, ax, lang, half=(17, 17)):  # half: the half-size of the value mark in pixels (a circle 17 × 17; a wider box for «+3.1»)
    """the label of each region: its preferred side first, else the first free side (no overlap with any circle, any other label, the note,
    the time box, the legend or the map edge); found once per language on a test frame and kept"""
    key = f'pos_{lang}'
    if key in CTX: return CTX[key]
    fig.canvas.draw(); r = fig.canvas.get_renderer(); axb = ax.get_window_extent(r)
    from matplotlib.transforms import Bbox
    fx = lambda x0, y0, x1, y1: Bbox([[axb.x0 + x0 * axb.width, axb.y0 + y0 * axb.height], [axb.x0 + x1 * axb.width, axb.y0 + y1 * axb.height]])
    # FIXED reserved places (not the texts of this frame, whose length changes with the hour or the scene): the explanation box, the time box
    taken = [fx(0.32, 0.74, 0.72, 0.99), fx(0.70, 0.78, 1.0, 0.99)]
    taken += [p.get_window_extent(r) for p in fig.patches if isinstance(p, FancyBboxPatch)]  # the legend box
    circ = [ax.transData.transform((q[3], q[4])) for q in REG14]
    from matplotlib.transforms import Bbox
    taken += [Bbox([[x - half[0], y - half[1]], [x + half[0], y + half[1]]]) for x, y in circ]
    hx, hy = half[0] + 7, half[1] + 7; C8 = [(hx, 0, 'left', 'center'), (-hx, 0, 'right', 'center'), (0, hy, 'center', 'bottom'), (0, -hy, 'center', 'top'), (hx, hy, 'left', 'bottom'), (-hx, hy, 'right', 'bottom'), (hx, -hy, 'left', 'top'), (-hx, -hy, 'right', 'top')]
    out = []
    for q in REG14:
        nm = q[2] if lang == 'ru' else q[1]; ok = None
        for dx, dy, ha, va in [(q[5], q[6], q[7], q[8])] + C8 + [(dx * 1.8, dy * 1.8, ha, va) for dx, dy, ha, va in C8]:
            t = ax.annotate(nm, (q[3], q[4]), xytext=(dx, dy), textcoords='offset pixels', ha=ha, va=va, fontsize=12.5, fontweight='semibold', bbox=dict(boxstyle='round,pad=0.28', fc='none', ec='none'))
            bb = t.get_bbox_patch().get_window_extent(r) if t.get_bbox_patch() is not None else t.get_window_extent(r)
            if t.get_bbox_patch() is not None: t.get_bbox_patch().set_visible(False)
            fig.canvas.draw(); bb = t.get_bbox_patch().get_window_extent(r); t.remove()
            inside = bb.x0 >= axb.x0 + 2 and bb.x1 <= axb.x1 - 2 and bb.y0 >= axb.y0 + 2 and bb.y1 <= axb.y1 - 2
            if inside and not any(bb.overlaps(o) for o in taken): ok = (dx, dy, ha, va); taken.append(bb); break
        out.append(ok or (q[5], q[6], q[7], q[8]))
    CTX[key] = out; return out


def note(ax, text):
    """a short explanation on the video, in the map's top-left corner"""
    ax.text(0.33, 0.975, text, transform=ax.transAxes, ha='left', va='top', fontsize=13, color=PV.INK, zorder=20, linespacing=1.4, wrap=True,
            bbox=dict(boxstyle='round,pad=0.55,rounding_size=0.6', fc='#ffffffee', ec='#14233a1f', lw=1))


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


def layout_check(fig, tag):
    """every text and label box of the frame against every other: print the pairs that overlap (LAYOUT_CHECK=1)"""
    fig.canvas.draw(); r = fig.canvas.get_renderer(); B = []
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text().strip(): continue
        p = t.get_bbox_patch(); bb = (p.get_window_extent(r) if p is not None else t.get_window_extent(r))
        B.append((t.get_text().replace('\n', ' ')[:24], bb))
    bad = [(a, b) for i, (a, x) in enumerate(B) for b, y in B[i + 1:] if x.overlaps(y) and x.intersection(x, y).width * x.intersection(x, y).height > 30]
    for a, b in bad: print('OVERLAP', tag, '|', a, '|', b, flush=True)
    return bad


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
    L = 0 if lang == 'ru' else 1; IXL = IX[lang]
    vals = [sample(fr['A'], r[3], r[4]) for r in REG14]
    note(ax, IXL['fnote'])
    corner_time(ax, fr['when'], X['tz']); legend_box(fig, X['leg'], [(col, f'{nm} · {a}–{b}' if b < 500 else f'{nm} · {a}+') for (a, b, col), nm in zip(CATS, X['cats'])] + [('#f3ead8', X['dust'])], hatch_last=True)
    POS = place_regions(fig, ax, 'f' + lang)
    for k, (r, aq) in enumerate(zip(REG14, vals)):
        main = k == 9
        ax.annotate(f'{aq:.0f}', (r[3], r[4]), ha='center', va='center', fontsize=13 if main else 11, fontweight='bold', color='white' if cat(aq) != 1 else PV.INK, zorder=8.5,
                    bbox=dict(boxstyle='circle,pad=0.4' if main else 'circle,pad=0.36', fc=CATS[cat(aq)][2], ec=PV.ORANGE if main else 'white', lw=2.6 if main else 2))
        ax.annotate(r[2] if lang == 'ru' else r[1], (r[3], r[4]), xytext=POS[k][:2], textcoords='offset pixels', ha=POS[k][2], va=POS[k][3], fontsize=12.5, fontweight='semibold', color='#26364d', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.28,rounding_size=0.7', fc='#ffffffd9', ec='none'))
    fig.text(0.728, 0.06, X['src'], fontsize=10.5, color='#5b6b7e', va='center')
    fig.text(0.728, 0.032, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=11, fontweight='semibold', color='#26364d', va='center')
    head(fig, IX[lang]['fc'] if CTX.get('towns_obs') else X['title'], None, '', fr['prog'])
    rows = [(REG14[k][2] if lang == 'ru' else REG14[k][1], vals[k], f'{vals[k]:.0f}', CATS[cat(vals[k])][2], k == 9) for k in C['rord']]  # a fixed order (the worst over the 72 hours first): the values change, the rows stay
    side_list(fig, IXL['reg'], IXL['regsub'], rows, 150)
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
    if os.environ.get('LAYOUT_CHECK') and not fr.get('card'): layout_check(fig, f'{lang}:{i}')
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


def side_list(fig, title, sub, rows, vmax, bw=0.115):  # bw: the bar's width (narrower when the values are long)
    """the right panel: one row per town — the name, a bar in the class colour, the value"""
    x0, x1, top = 0.728, 0.985, 0.875; n = max(len(rows), 1); rh = min(0.052, 0.80 / n)
    fig.text(x0, top, title, fontsize=15, fontweight='bold', color=PV.INK, va='center')
    if sub: fig.text(x0, top - 0.03, sub, fontsize=11.5, color=PV.MUTED, va='center')
    y = top - 0.075
    for name, val, txt, col, hl in rows:
        if hl: fig.patches.append(FancyBboxPatch((x0 - 0.006, y - rh * 0.42), x1 - x0 + 0.012, rh * 0.84, boxstyle='round,pad=0,rounding_size=0.004', transform=fig.transFigure, fc='#fff3e8', ec='none', zorder=0.5))
        fig.text(x0, y, name, fontsize=13 if hl else 12.5, fontweight='bold' if hl else 'semibold', color=PV.INK, va='center')
        bx0 = x0 + 0.098; w = bw * min(1.0, max(val, 0) / vmax)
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
    C = CTX; X = IX[lang]
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor('white')
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True  # a clean map, no degree labels (they took the room of the list)
    for r in C['sea']: ax.fill(r[:, 0], r[:, 1], fc=PV.SEA, ec='#b9cfe3', lw=0.6, zorder=0.5)
    if C['relief'] is not None: ax.imshow(C['relief'], extent=(EXT[0], EXT[1], LA0, LA1), origin='upper', interpolation='bilinear', aspect='auto', zorder=0.6)
    for rings, col, lw, z in C['borders']: ax.add_collection(LineCollection(rings, colors=col, linewidths=lw, zorder=z, capstyle='round', joinstyle='round'))
    note(ax, X['note']); d = dt.date.fromisoformat(C['obs_date']); corner_time(ax, f"{X['when']}: {d:%d.%m.%Y}", '')
    legend_box(fig, 'IZA' if lang != 'ru' else 'ИЗА', [(col, f'{nm} < {b}' if a == 0 else f'{nm} {a}–{b}' if b < 999 else f'{nm} ≥ {a}') for (a, b, col), nm in zip(IZA, X['cats'])])
    POS = place_regions(fig, ax, 'o' + lang)
    RG = C['regs_obs']; shown = fr['shown']; f1 = (lambda v: f'{v:.1f}'.replace('.', ',')) if lang == 'ru' else (lambda v: f'{v:.1f}')
    for c in RG[:shown]:
        r = REG14[[q[1] for q in REG14].index(c['uz'])]; v = c['iza']; col = IZA[icat(v)][2] if v is not None else '#b8c1cc'
        ax.annotate(f1(v) if v is not None else '—', (r[3], r[4]), ha='center', va='center', fontsize=11, fontweight='bold', color='white' if v is None or icat(v) != 1 else PV.INK, zorder=8.5,
                    bbox=dict(boxstyle='circle,pad=0.38', fc=col, ec=PV.ORANGE if c is RG[shown - 1] and fr.get('pop') else 'white', lw=2.6 if c is RG[shown - 1] and fr.get('pop') else 1.8))
        kk = [q[1] for q in REG14].index(c['uz']); ax.annotate(c['ru'] if lang == 'ru' else c['uz'], (r[3], r[4]), xytext=POS[kk][:2], textcoords='offset pixels', ha=POS[kk][2], va=POS[kk][3], fontsize=12.5, fontweight='semibold', color='#26364d', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.28,rounding_size=0.7', fc='#ffffffd9', ec='none'))
    fig.text(0.728, 0.06, X['src'], fontsize=10.5, color='#5b6b7e', va='center')
    fig.text(0.728, 0.032, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=11, fontweight='semibold', color='#26364d', va='center')
    head(fig, X['title'], None, f"{len(C['stations'])} · {'станций' if lang == 'ru' else 'stansiya'}", fr['prog'])
    side_list(fig, X['rank'].split(':')[0], X['rank'].split(':', 1)[1].strip(), [(c['ru'] if lang == 'ru' else c['uz'], (c['iza'] or 0) * fr.get('grow', 1.0), f1(c['iza'] * fr.get('grow', 1.0)) if c['iza'] is not None else '—', IZA[icat(c['iza'])][2] if c['iza'] is not None else '#b8c1cc', c['uz'] == 'Toshkent sh.') for c in RG[:shown]], max(7.0, max([c['iza'] or 0 for c in RG] or [1])))
    if os.environ.get('LAYOUT_CHECK'): layout_check(fig, f'obs {lang}:{i}')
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
    S = fetch_stations(); T = cities_of(S); RG = regions_of(S); RGs = sorted(RG, key=lambda c: -(c['iza'] if c['iza'] is not None else -1))
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), source='monitoring.meteo.uz', stations=S, towns=T, regions=RGs), open(out / 'stations.json', 'w'), ensure_ascii=False)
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
               hl=[f"{loc(times[k]):%d.%m %H}:00" if n_ % 4 == 0 else '' for n_, k in enumerate(idx)], tord=[int(k) for k in np.argsort([-float(np.nanmean(D['t_us_aqi'][n_, idx])) for n_ in range(len(PV.TOWNS))])], frames={}, dir={}, stations=S, towns_obs=T, regs_obs=RGs, obs_date=max([x['date'] for x in S] or [dt.date.today().isoformat()]))
    CTX['rord'] = [int(k) for k in np.argsort([-np.mean([sample(Ag[k_], r[3], r[4]) for k_ in idx]) for r in REG14])]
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
        if T:  # the official part: the regions appear one by one (the dirtiest first), the bars grow, then a pause
            n = len(RGs); step = min(0.18, 3.6 / n)
            OB += [dict(mode='obs', shown=0, grow=0.0, prog=0.0, d=0.6)]
            OB += [dict(mode='obs', shown=k + 1, pop=True, grow=(k + 1) / n, prog=0.5 * (k + 1) / n, d=step) for k in range(n)]
            OB += [dict(mode='obs', shown=n, grow=1.0, prog=0.5, d=4.0)]
        F = [dict(f, prog=(0.5 + 0.5 * f['prog']) if T else f['prog']) for f in F]
        CTX['frames'][lang] = intro + OB + F + [dict(F[-1], card='end', d=3.0)]; CTX['dir'][lang] = tempfile.mkdtemp()
    jobs = [(l, i) for l in langs for i in range(len(CTX['frames'][l]))]
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        list(pool.imap_unordered(draw, jobs, chunksize=4))
        for l in langs: print(pool.apply(encode, (l, str(out))), flush=True)
    fc = []  # the 72 hours in numbers: the worst hour of each region (the channel's text)
    for r in REG14:
        ser = [sample(Ag[k], r[3], r[4]) for k in idx]; j = int(np.argmax(ser))
        fc.append(dict(ru=r[2], uz=r[1], max=round(ser[j]), at=f"{loc(times[idx[j]]):%Y-%m-%dT%H:00}", cat=cat(ser[j]), mean=round(float(np.mean(ser)))))
    fc.sort(key=lambda x: -x['max'])
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), hours=72, first=str(times[idx[0]]), last=str(times[idx[-1]]), fetched=float(D['fetched']), obs_date=CTX['obs_date'], stations=len(S), towns=len(T), fc=fc), open(out / 'meta.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
