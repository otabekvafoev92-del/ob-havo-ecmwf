"""Fog over Uzbekistan for the next 24 hours, hour by hour, as a Full HD video in the Osmon look; and the list of the districts
with fog (out/fog.json, read by the bot). Data: the Open-Meteo forecast (ECMWF IFS, ICON, GFS — the best model for each place):
the visibility and the weather code on a 0.75° grid and at the 199 district centres. Fog: weather code 45/48 or visibility under
1 km; haze 1–2 km. The models are fetched at most every 3 hours (out/fog_raw.npz); every hourly run moves the 24-hour window.
Usage: python tools/fog_video.py out ru,uz [previous fog_raw.npz]  →  out/fog24_{lang}.mp4, out/fog.json, out/fog_raw.npz"""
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
import sys as _sb, pathlib as _pb; _sb.path.insert(0, str(_pb.Path(__file__).resolve().parents[1])); import prob.brand as BRS_
import air_video as AV  # the common layout of the Uzbekistan videos: the big map, the legend in its corner, the time in the other, the 14 regions on the right

W, H, DPI = PV.W, PV.H, PV.DPI
MAP = AV.MAP; LA0, LA1 = AV.LA0, AV.LA1; LC = AV.LC
COSL = math.cos(math.radians((LA0 + LA1) / 2)); SPAN = (LA1 - LA0) / COSL * (MAP[2] * W) / (MAP[3] * H); EXT = (LC - SPAN / 2, LC + SPAN / 2)
LATS = np.round(np.arange(35.5, 47.6, 1.0), 2); LONS = np.round(np.arange(50.5, 80.6, 1.0), 2)  # 1° grid (fog is local: the 199 districts carry the detail)
API = 'https://api.open-meteo.com/v1/forecast'
GA = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']
FOGC = ['#c9d8e8', '#8ea4bd', '#5b6d85']; CLEAR = '#d6ebd0'  # haze, fog, thick fog; clear (the legend and the map: the very same colours, as layers)
FLEV = [-1, 0.1, 0.556, 0.833, 2]  # fogness: clear < 0.1 (≥ 1.8 km) · haze · fog (< 1 km) · thick (< 500 m)
TX = {'ru': dict(title='Туман · 24 часа', tz='по Ташкенту', src='Open-Meteo: ECMWF, ICON, GFS · видимость', vis='видимость', fog='туман', clear='ясно',
                 leg=['дымка 1–2 км', 'туман 0,5–1 км', 'густой туман < 500 м'], chart='Районов Узбекистана в тумане по часам', km='км', m='м', wd=['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'],
                 intro1='Туман', intro2='на 24 часа по районам Узбекистана', end1='Туман в вашем районе', end2='в Telegram-боте @ObHavo_ECMWF_bot', nofog='тумана не ожидается', note='Туман — видимость меньше 1 км.\nЧисло в кружке — сколько районов\nобласти в тумане в этот час.', reg='Области · районы в тумане', regsub='сколько районов в тумане · по часам', ofx='из'),
      'uz': dict(title='Tuman · 24 soat', tz='Toshkent vaqti', src='Open-Meteo: ECMWF, ICON, GFS · ko‘rinish', vis='ko‘rinish', fog='tuman', clear='ochiq',
                 leg=['g‘ubor 1–2 km', 'tuman 0,5–1 km', 'quyuq tuman < 500 m'], chart='O‘zbekistonda tumanli tumanlar soni (soatma-soat)', km='km', m='m', wd=['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
                 intro1='Tuman', intro2='O‘zbekiston tumanlari bo‘yicha 24 soatga', end1='Tumaningizdagi tuman', end2='Telegram-botda: @ObHavo_ECMWF_bot', nofog='tuman kutilmaydi', note='Tuman — ko‘rinish 1 km dan kam.\nDoiradagi son — shu soatda viloyatning\nnechta tumanida tuman borligi.', reg='Viloyatlar · tumanli tumanlar', regsub='nechta tumanda tuman · soatma-soat', ofx='dan')}
CTX = {}


def fetch(lats, lons, hours=30):
    out_v, out_c, times = [], [], None
    for i in range(0, len(lats), 100):
        r = None
        for _ in range(8):
            try:
                r = requests.get(API, params=dict(latitude=','.join(f'{x:.3f}' for x in lats[i:i + 100]), longitude=','.join(f'{x:.3f}' for x in lons[i:i + 100]),
                                                  hourly='visibility,weather_code', forecast_hours=hours, past_hours=1, timezone='GMT'), timeout=180)
                if r.status_code == 200: break
                print('fog api', r.status_code, r.text[:120], flush=True)
            except Exception as e: print('fog api', e, flush=True)
            time.sleep(61 if r is not None and r.status_code == 429 else 5)
        if r is None or r.status_code != 200: raise RuntimeError('fog api failed')
        J = r.json(); J = J if isinstance(J, list) else [J]
        for j in J:
            times = times or j['hourly']['time']
            out_v.append([np.nan if x is None else x for x in j['hourly']['visibility']]); out_c.append([0 if x is None else x for x in j['hourly']['weather_code']])
        time.sleep(0.5)
    return np.array(out_v, np.float32), np.array(out_c, np.int16), times


def get_data(prev):
    if prev and pathlib.Path(prev).exists():
        z = np.load(prev, allow_pickle=True)
        if z['gv'].shape[:2] == (len(LATS), len(LONS)) and time.time() - float(z['fetched']) < 2.5 * 3600: print('fog data from the last fetch', flush=True); return {k: z[k] for k in z.files}
    gl, go = np.meshgrid(LATS, LONS, indexing='ij')
    gv, gc, times = fetch(gl.ravel(), go.ravel())
    dv, dc, _ = fetch(np.array([d['c'][1] for d in GA['adm2']]), np.array([d['c'][0] for d in GA['adm2']]))
    tv, tc, _ = fetch(np.array([t[2] for t in PV.TOWNS]), np.array([t[3] for t in PV.TOWNS]))
    return dict(gv=gv.reshape(len(LATS), len(LONS), -1), gc=gc.reshape(len(LATS), len(LONS), -1), dv=dv, dc=dc, tv=tv, tc=tc, times=np.array(times), fetched=np.array(time.time()))


def fogness(v, c):
    """0 clear … 1 thick fog: the weather code fog (45, 48) or the visibility (haze from 2 km, fog under 1 km, thick under 500 m)."""
    f = np.clip((2000 - np.nan_to_num(v, nan=24000)) / 1800, 0, 1)
    return np.maximum(f, np.where(np.isin(c, (45, 48)), 0.75, 0))


def vis_text(v, c, X):
    if np.isin(c, (45, 48)) and (not np.isfinite(v) or v >= 1000): v = 600
    if not np.isfinite(v) or v >= 10000: return '10+'
    return f'{max(v, 100) / 1000:.1f}'.replace('.', ',')  # km, as the legend says


def draw(job):
    lang, i = job; C = CTX; fr = C['frames'][lang][i]; X = TX[lang]; Lk = 'ru' if lang == 'ru' else 'uz'
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor('white')
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True
    for r in C['sea']: ax.fill(r[:, 0], r[:, 1], fc=PV.SEA, ec='#b9cfe3', lw=0.6, zorder=0.5)
    if C['relief'] is not None: ax.imshow(C['relief'], extent=(EXT[0], EXT[1], LA0, LA1), origin='upper', interpolation='bilinear', aspect='auto', zorder=0.6)
    a_in = fr.get('fade', 1.0)
    cs = ax.contourf(C['lon'], C['lat'], fr['F'], levels=FLEV, colors=[CLEAR] + FOGC, alpha=0.9 * a_in, antialiased=True, zorder=2)  # the layers of the legend
    from matplotlib.patches import PathPatch; from matplotlib.path import Path as MP
    clip = PathPatch(MP.make_compound_path(*[MP(np.asarray(r_)) for r_ in C['uzrings']]), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clip); cs.set_clip_path(clip)  # Uzbekistan only, to its very border
    ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL)
    for rings, col, lw, z in C['borders']: ax.add_collection(LineCollection(rings, colors=col, linewidths=lw, zorder=z, capstyle='round', joinstyle='round'))
    AV.note(ax, X['note']); AV.corner_time(ax, fr['when'], X['tz'])
    AV.legend_box(fig, X['vis'] + ', ' + X['km'], [(CLEAR, X['clear'] + ' > 2 ' + X['km'])] + [(c, nm) for c, nm in zip(FOGC, X['leg'])])
    POS = AV.place_regions(fig, ax, 'fog' + lang)
    cnt, tot = fr['cnt'], C['tot']
    for k, r in enumerate(AV.REG14):
        n = cnt[k]; sh = n / max(tot[k], 1); col = '#5aa469' if n == 0 else FOGC[2] if sh >= 0.3 else FOGC[1]
        ax.annotate(str(n), (r[3], r[4]), ha='center', va='center', fontsize=11.5, fontweight='bold', color='white', zorder=8.5, bbox=dict(boxstyle='circle,pad=0.4', fc=col, ec=PV.ORANGE if k == 9 else 'white', lw=2.4 if k == 9 else 1.8))
        ax.annotate(r[2] if lang == 'ru' else r[1], (r[3], r[4]), xytext=POS[k][:2], textcoords='offset pixels', ha=POS[k][2], va=POS[k][3], fontsize=12.5, fontweight='semibold', color='#26364d', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.28,rounding_size=0.7', fc='#ffffffd9', ec='none'))
    rows = [(AV.REG14[k][2] if lang == 'ru' else AV.REG14[k][1], cnt[k] / max(tot[k], 1), f"{cnt[k]} / {tot[k]}", '#5aa469' if cnt[k] == 0 else FOGC[2] if cnt[k] / max(tot[k], 1) >= 0.3 else FOGC[1], k == 9) for k in C['rord']]
    AV.side_list(fig, X['reg'], X['regsub'], rows, 1.0); BRS_.seal(fig, 0.952, 0.858, 112)   # 21.12.2026: the Osmon seal on the panel
    fig.text(0.728, 0.06, X['src'], fontsize=10.5, color='#5b6b7e', va='center'); fig.text(0.728, 0.032, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=11, fontweight='semibold', color='#26364d', va='center')
    AV.head(fig, X['title'], None, X['nofog'] if fr['n'] == 0 else f"{fr['n']} " + ('районов в тумане' if lang == 'ru' else 'tumanda tuman'), fr['prog'])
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
    if os.environ.get('LAYOUT_CHECK') and not fr.get('card'): AV.layout_check(fig, f'fog {lang}:{i}')
    fig.savefig(pathlib.Path(C['dir'][lang]) / f'{i:04d}.png', dpi=DPI, facecolor='white'); plt.close(fig)


def encode(lang, out):
    fd = pathlib.Path(CTX['dir'][lang]); F = CTX['frames'][lang]
    (fd / 'list.txt').write_text(''.join(f"file '{i:04d}.png'\nduration {fr['d']}\n" for i, fr in enumerate(F)) + f"file '{len(F) - 1:04d}.png'\n")
    dst = pathlib.Path(out) / f'fog24_{lang}.mp4'; tmp = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(fd / 'list.txt'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a',
                    '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '20', '-maxrate', '2500k', '-bufsize', '5000k', '-preset', 'slow', '-tune', 'animation',
                    '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(dst); shutil.rmtree(fd); return f'{dst} {dst.stat().st_size // 1024} KB'


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); langs = (sys.argv[2] if len(sys.argv) > 2 else 'ru,uz').split(',')
    D = get_data(sys.argv[3] if len(sys.argv) > 3 else None); np.savez_compressed(out / 'fog_raw.npz', **D)
    times = [dt.datetime.fromisoformat(str(t)) for t in D['times']]; now = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    k0 = next((k for k, t in enumerate(times) if t >= now), 0); idx = list(range(k0, min(k0 + 25, len(times)), 3))  # a step of 3 hours
    loc = lambda t: t + dt.timedelta(hours=5)
    # the list for the bot: the districts with fog in the window, from when to when, the lowest visibility
    A2 = GA['adm2']; regs = {}
    for j, d in enumerate(A2):
        hrs = [k for k in idx if fogness(D['dv'][j, k], D['dc'][j, k]) >= 0.55]
        if not hrs: continue
        vv = [float(D['dv'][j, k]) for k in hrs if np.isfinite(D['dv'][j, k])]
        regs.setdefault(d['p'], []).append(dict(ru=d['name']['ru'], uz=d['name']['uz'], frm=loc(times[hrs[0]]).strftime('%Y-%m-%dT%H:%M'), to=loc(times[hrs[-1]]).strftime('%Y-%m-%dT%H:%M'),
                                                vis=min(vv) if vv else None, lat=d['c'][1], lon=d['c'][0]))
    R = [dict(ru=GA['adm1'][p]['name']['ru'], uz=GA['adm1'][p]['name']['uz'], districts=sorted(v, key=lambda x: x['frm'])) for p, v in sorted(regs.items())]
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), video=True, regions=R), open(out / 'fog.json', 'w'), ensure_ascii=False)
    print('fog districts', sum(len(r['districts']) for r in R), flush=True)
    UP = 6; lat = np.linspace(LATS[0], LATS[-1], len(LATS) * UP); lon = np.linspace(LONS[0], LONS[-1], len(LONS) * UP)
    # the fog field: the grid, sharpened by the 199 district centres (fog is local: each district a soft spot ~25 km)
    LL, LA_ = np.meshgrid(lon, lat); dl = np.array([d['c'][0] for d in GA['adm2']]); da = np.array([d['c'][1] for d in GA['adm2']])
    ix = np.clip(np.searchsorted(lon, dl), 0, len(lon) - 1); iy = np.clip(np.searchsorted(lat, da), 0, len(lat) - 1)
    def field(k):
        g = zoom(fogness(D['gv'][..., k], D['gc'][..., k]), UP, order=1); spot = np.zeros_like(g)
        np.maximum.at(spot, (iy, ix), fogness(D['dv'][:, k], D['dc'][:, k]))
        spot = gaussian_filter(spot, 2.2); spot = spot / max(spot.max(), 1e-6) * fogness(D['dv'][:, k], D['dc'][:, k]).max() if spot.max() > 0 else spot
        return np.clip(np.maximum(gaussian_filter(g, 2.5), spot), 0, 1)
    Fg = {k: field(k) for k in idx}
    import matplotlib.path as mpath
    G0 = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']['UZ']; LLf = np.column_stack([LL.ravel(), LA_.ravel()]); msk = np.zeros(LL.size, bool)
    for r_ in G0['rings']: msk |= mpath.Path(np.asarray(r_)).contains_points(LLf)
    uzmask = msk.reshape(LL.shape); (out / 'style.txt').write_text('layers-14\n')
    count = [int(sum(fogness(D['dv'][j, k], D['dc'][j, k]) >= 0.55 for j in range(len(A2)))) for k in idx]
    import matplotlib.path as mpath  # the region of each district (14): the smallest region whose border holds its centre (the city inside its oblast)
    P1 = [[mpath.Path(np.asarray(r_)) for r_ in a_['r']] for a_ in GA['adm1']]
    def reg(d):
        inn = [q for q, rings in enumerate(P1) if any(pp.contains_point(tuple(d['c'])) for pp in rings)]
        q = min(inn, key=lambda q: len(GA['adm1'][q]['r'][0])) if inn else d.get('p'); return AV.reg_of(GA['adm1'][q]['name']['ru']) if q is not None else None
    rg = [reg(d) for d in A2]
    tot = [sum(1 for x in rg if x == q) for q in range(14)]
    cntk = {k: [int(sum(1 for j in range(len(A2)) if rg[j] == q and fogness(D['dv'][j, k], D['dc'][j, k]) >= 0.55)) for q in range(14)] for k in idx}
    rord = [int(q) for q in np.argsort([-sum(cntk[k][q] for k in idx) / max(tot[q], 1) for q in range(14)], kind='stable')]
    WAT = json.load(open(ROOT / 'prob' / 'geo_water.json')); G = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']
    CTX.update(sea=[np.asarray(r) for r in WAT['ocean']] + [np.asarray(l_['r']) for l_ in WAT['lakes']], lat=lat, lon=lon, relief=PV.relief_layer(EXT[0], EXT[1], LA0, LA1), count=count,
               borders=[([np.asarray(r) for k, c in G.items() if k != 'UZ' for r in c['rings']], '#a3acb6', 1.0, 3), ([np.asarray(r) for a in GA['adm1'] for r in a['r']], '#b7c0ca', 0.8, 3.05),
                        ([np.asarray(r) for r in G['UZ']['rings']], '#1c2633', 2.6, 3.3)], hl=[f"{loc(times[k]):%H}:00" for k in idx], frames={}, dir={}, tot=tot, rord=rord, uzmask=uzmask, uzrings=G0['rings'])
    N = 12  # in-between frames per 3-hour step
    for lang in langs:
        X = TX[lang]; Lk = 'ru' if lang == 'ru' else 'uz'; F = []
        for n_, k in enumerate(idx):
            j2 = idx[min(n_ + 1, len(idx) - 1)]
            dots = [tuple(A2[j]['c']) for j in range(len(A2)) if fogness(D['dv'][j, k], D['dc'][j, k]) >= 0.55]
            for q in range(N if n_ < len(idx) - 1 else 1):
                a = q / N; t = loc(times[k])
                F.append(dict(F=(1 - a) * Fg[k] + a * Fg[j2], dots=dots, cnt=cntk[k], n=count[n_], s=n_, when=f"{X['wd'][t.weekday()]} {t:%d.%m} · {t:%H}:00", prog=(n_ + a) / max(1, len(idx) - 1), d=2.25 / N))
        F[-1] = dict(F[-1], d=1.5)
        intro = [dict(F[0], card='intro', a=1.0, fade=0.0, d=1.4)] + [dict(F[0], card='intro', a=float(a_), fade=float(1 - a_), d=0.07) for a_ in np.linspace(1, 0, 9)[1:]]
        CTX['frames'][lang] = intro + F + [dict(F[-1], card='end', d=3.0)]; CTX['dir'][lang] = tempfile.mkdtemp()
    jobs = [(l, i) for l in langs for i in range(len(CTX['frames'][l]))]
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        list(pool.imap_unordered(draw, jobs, chunksize=4))
        for l in langs: print(pool.apply(encode, (l, str(out))), flush=True)


if __name__ == '__main__':
    main()
