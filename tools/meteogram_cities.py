"""A horizontal meteogram video (1920×1080, tools/mgram_h.html) for every regional centre of Uzbekistan: 7 days in 3-hour steps —
weather icons, temperature / dew point, wind / gusts, clouds by height with pressure and precipitation, the freezing level —
the rows named on the left like a classic meteogram, each row lit in turn with a line saying what it shows; soft music; uz and ru.
→ OUTDIR/mg_<id>_<lang>.mp4 and OUTDIR/mgcities.json. The bot posts them to the channel (albums), then each subscriber gets their city.
Usage: python3 tools/meteogram_cities.py OUTDIR [--fake] [--only tashkent]"""
import json, pathlib, subprocess, sys, tempfile, time, datetime as dt, shutil
from concurrent.futures import ProcessPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import meteogram_video as M

CITIES = [('tashkent', 'Toshkent', 'Ташкент', 41.311, 69.279), ('nurafshon', 'Nurafshon', 'Нурафшон', 41.04, 69.36), ('samarkand', 'Samarqand', 'Самарканд', 39.655, 66.976),
          ('bukhara', 'Buxoro', 'Бухара', 39.768, 64.421), ('andijan', 'Andijon', 'Андижан', 40.783, 72.344), ('fergana', 'Farg‘ona', 'Фергана', 40.384, 71.784),
          ('namangan', 'Namangan', 'Наманган', 40.998, 71.673), ('karshi', 'Qarshi', 'Карши', 38.861, 65.79), ('termez', 'Termiz', 'Термез', 37.224, 67.278),
          ('jizzakh', 'Jizzax', 'Джизак', 40.116, 67.842), ('gulistan', 'Guliston', 'Гулистан', 40.49, 68.78), ('navoi', 'Navoiy', 'Навои', 40.103, 65.374),
          ('urgench', 'Urganch', 'Ургенч', 41.55, 60.631), ('nukus', 'Nukus', 'Нукус', 42.461, 59.611)]


SITE = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf'


def region_grid(fake=False):
    """The site's hourly grid over Uzbekistan (prob/hr/UZ_live: chance of rain/snow, temperature, clouds), thinned to ~110 px wide."""
    import numpy as np, requests
    if fake:
        nx, ny, NH = 110, 56, 180; rnd = np.random.default_rng(4)
        from scipy.ndimage import gaussian_filter
        P = np.clip(gaussian_filter(rnd.standard_normal((NH, ny, nx)), (6, 5, 5)) * 600 + 20, 0, 100); T = np.full_like(P, 3.0); T[:, :ny // 3] = -3; C = np.clip(P / 80 + 0.2, 0, 1)
        start = (dt.datetime.utcnow() + dt.timedelta(hours=5)).strftime('%Y-%m-%dT00:00'); return dict(start=start, lon=[55.5, 73.5], lat=[46.0, 37.0], P=P, T=T, C=C)
    J = requests.get(SITE + '/prob/hr/UZ_live.json', timeout=60).json(); b = requests.get(SITE + '/prob/hr/UZ_live.bin', timeout=120).content
    nx, ny, NH = J['nx'], J['ny'], J['hours']; a = np.frombuffer(b, np.uint8)[:NH * 4 * ny * nx].reshape(NH, 4, ny, nx).astype(np.float32)
    a[a == 255] = np.nan; st = max(1, int(np.ceil(nx / 110)))
    sc = J.get('scale', [[2.5, 0], [2, 60], [250, 0], [5, 0]]); f = lambda k: (a[:, k, ::st, ::st] / sc[k][0] - sc[k][1])
    return dict(start=J['start'], lon=J['lon'], lat=J['lat'], P=f(0), T=f(1), C=f(2))


def map_frames(G, times):
    """The grid at each column's time: one int per cell = chance (0–100) + 128 if snow + 256 × clouds (0–9)."""
    import numpy as np
    t0 = dt.datetime.fromisoformat(G['start']); out = []
    for tm in times:
        h = int(round((dt.datetime.fromisoformat(tm) - t0).total_seconds() / 3600)); h = max(0, min(G['P'].shape[0] - 1, h))
        P, T, C = np.nan_to_num(G['P'][h]), np.nan_to_num(G['T'][h], nan=5), np.nan_to_num(G['C'][h])
        out.append((np.clip(np.round(P), 0, 100) + 128 * (T <= 0.5) + 256 * np.clip(np.round(C * 9), 0, 9)).astype(int).ravel().tolist())
    ny, nx = G['P'].shape[1:]; return dict(nx=int(nx), ny=int(ny), lon=G['lon'], lat=G['lat'], f=out)


def wide_frames(times, fake=False):
    """The global multimodel forecast (the site's prob/d5: 0.5°, 6-hour windows) over the map's box, at each column's time — the weather beyond
    the region's own grid, so rain and snow reach past the borders. Packed like map_frames."""
    import numpy as np, io, requests
    from PIL import Image
    lo0, lo1, la0, la1 = 52.0, 77.0, 34.5, 48.5
    if fake:
        from scipy.ndimage import gaussian_filter
        rnd = np.random.default_rng(7); nx, ny = 50, 28; out = []
        for k in range(len(times)):
            P = np.clip(gaussian_filter(rnd.standard_normal((ny, nx)), 3) * 500, 0, 100); out.append((np.round(P) + 256 * 3).astype(int).ravel().tolist())
        return dict(nx=nx, ny=ny, lon=[lo0, lo1], lat=[la1, la0], f=out)
    ix = requests.get(SITE + '/prob/d5/index.json', timeout=60).json(); run = dt.datetime.fromisoformat(ix['run'].replace('Z', '')[:19])
    c0, c1 = int((lo0 - ix['lon0']) / ix['d']), int((lo1 - ix['lon0']) / ix['d']) + 1; r0, r1 = int((ix['lat0'] - la1) / ix['d']), int((ix['lat0'] - la0) / ix['d']) + 1
    cent = [s - w / 2 for s, w in zip(ix['steps'], ix['win'])]; cache = {}; out = []
    for tm in times:
        hrs = (dt.datetime.fromisoformat(tm) - dt.timedelta(hours=5) - run).total_seconds() / 3600; i = int(np.argmin([abs(c - hrs) for c in cent]))
        if i not in cache:
            im = np.asarray(Image.open(io.BytesIO(requests.get(f"{SITE}/prob/d5/s{ix['steps'][i]:03d}.png", timeout=60).content)).convert('RGB'))[r0:r1, c0:c1].astype(float)
            P, T, C = im[..., 0] / 2.5, im[..., 1] / 2 - 60, im[..., 2] / 250
            cache[i] = (np.clip(np.round(P), 0, 100) + 128 * (T <= 0.5) + 256 * np.clip(np.round(C * 9), 0, 9)).astype(int).ravel().tolist()
        out.append(cache[i])
    return dict(nx=c1 - c0, ny=r1 - r0, lon=[ix['lon0'] + c0 * ix['d'], ix['lon0'] + (c1 - 1) * ix['d']], lat=[ix['lat0'] - r0 * ix['d'], ix['lat0'] - (r1 - 1) * ix['d']], f=out)


def video(job):
    """One city in one language: the frames from the page, then the music, → mg_<id>_<lang>.mp4"""
    cid, L, data, out = job
    from playwright.sync_api import sync_playwright
    import music
    tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir()
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1920, 'height': 1080})
        pg.goto((ROOT / 'tools' / 'mgram_h.html').as_uri()); pg.wait_for_timeout(1500)
        n = pg.evaluate('d => window.init(d)', data); slow = float(__import__('os').environ.get('MG_SLOW', '1'))   # MG_SLOW=2: half speed (19.12.2026 versions)
        for k in range(int(n * slow)):
            pg.evaluate(f'window.frame({k / slow})'); pg.screenshot(path=str(fr / f'{k:05d}.jpg'), type='jpeg', quality=90)
        n = int(n * slow); br.close()
    secs = n / 25; music.write(tmp / 'm.wav', music.make_calm(secs) * 0.8)
    dst = pathlib.Path(out) / f'mg_{cid}_{L}.mp4'; part = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '25', '-i', str(fr / '%05d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '128k', '-shortest', str(part)], check=True)
    part.rename(dst); shutil.rmtree(tmp, ignore_errors=True); return dst.name


def video_all(L, intro_data, city_jobs, out):
    """ONE video in language L with every city: the big map first (14 s, neutral title), then each city's chart (10 s) → mg_all_<L>.mp4"""
    from playwright.sync_api import sync_playwright
    import music
    tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir(); k0 = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1920, 'height': 1080})
        pg.goto((ROOT / 'tools' / 'mgram_h.html').as_uri()); pg.wait_for_timeout(1500)
        pg.evaluate("window.mode('intro')"); n = pg.evaluate('d => window.init(d)', intro_data)
        for k in range(int(14.0 * 25)):  # only the map part (and its fade into the chart)
            pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k0:05d}.jpg'), type='jpeg', quality=88); k0 += 1
        pg.evaluate("window.mode('city')")
        for data in city_jobs:
            n = pg.evaluate('d => window.init(d)', data)
            for k in range(n):
                pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k0:05d}.jpg'), type='jpeg', quality=88); k0 += 1
        br.close()
    secs = k0 / 25; music.write(tmp / 'm.wav', music.make_calm(secs) * 0.8)
    dst = pathlib.Path(out) / f'mg_all_{L}.mp4'; part = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '25', '-i', str(fr / '%05d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'libx264', '-crf', '23', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '128k', '-shortest', str(part)], check=True)
    part.rename(dst); shutil.rmtree(tmp, ignore_errors=True); return dst.name


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); fake = '--fake' in sys.argv
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    jobs, meta = [], []
    try: RG = region_grid(fake)
    except Exception as e: print('no region grid', e, flush=True); RG = None
    G = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']['UZ']['rings']
    UZ = [[[round(x, 2), round(y, 2)] for x, y in r[::2]] for r in G if len(r) > 20]  # the country's outline (every 2nd point) for the small map
    TW = [[c[0], c[3], c[4], c[1], c[2]] for c in CITIES]
    BB = (54.5, 74.5, 36.2, 46.6)  # the map's box with a margin
    inbb = lambda r: any(BB[0] <= x <= BB[1] and BB[2] <= y <= BB[3] for x, y in r)
    GC = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']
    NB = [dict(id=k, r=[[[round(x, 2), round(y, 2)] for x, y in r] for r in GC[k]['rings'] if inbb(r)]) for k in ('KZ', 'KG', 'TJ', 'TM', 'AF') if k in GC]
    GW = json.load(open(ROOT / 'prob' / 'geo_water.json'))
    WAT = [[[round(x, 2), round(y, 2)] for x, y in r] for r in list(GW['ocean']) + [l['r'] for l in GW['lakes']] if inbb(r)]
    RIV = [[[round(x, 2), round(y, 2)] for x, y in v['c']] for v in GW['rivers'] if inbb(v['c'])]
    A1 = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']  # the regions, for the map's lines and the city's region
    ADM = [dict(c=[sum(x for r in a['r'] for x, _ in r) / max(1, sum(len(r) for r in a['r'])), sum(y for r in a['r'] for _, y in r) / max(1, sum(len(r) for r in a['r']))],
                r=[[[round(x, 2), round(y, 2)] for x, y in r] for r in a['r']]) for a in A1]
    for cid, uz, ru, la, lo in CITIES:
        if only and cid != only: continue
        try: P = M.place(dict(lat=la, lon=lo, elev=None), fake)
        except Exception as e: print('skip', cid, e, flush=True); continue
        MF = map_frames(RG, P['time']) if RG is not None else None
        try: WF = wide_frames(P['time'], fake)
        except Exception as e: print('no wide grid', e, flush=True); WF = None
        for L in ('uz', 'ru'):
            days = [f"{M.WD[L][dt.date.fromisoformat(d).weekday()]} {int(d[8:10])}" for d in dict.fromkeys(t[:10] for t in P['time'])]
            jobs.append((cid, L, dict(lang=L, name=uz if L == 'uz' else ru, days=days, mapf=MF, mapw=WF, uz=UZ, adm=ADM, nb=NB, wat=WAT, riv=RIV, towns=TW, cid=cid, lat=la, lon=lo, **{k: P[k] for k in ('time', 't', 'td', 'ws', 'wg', 'wd', 'code', 'pr', 'sn', 'p', 'fz', 'clouds')}), str(out)))
        meta.append(dict(id=cid, uz=uz, ru=ru, lat=la, lon=lo)); time.sleep(1.2)
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(video, jobs): print('done', r, flush=True)
    allv = False
    if not only and not fake:  # the one video with every city, per language
        for L in ('uz', 'ru'):
            mine = [j[2] for j in jobs if j[1] == L]
            if len(mine) < 2: continue
            intro = dict(mine[0], name='O‘zbekiston' if L == 'uz' else 'Узбекистан', cid='', lat=0, lon=0)
            try: print('done', video_all(L, intro, mine, out), flush=True); allv = True
            except Exception as e: print('all-video failed', L, e, flush=True)
    json.dump(dict(all=allv, made=(dt.datetime.utcnow() + dt.timedelta(hours=5)).isoformat(timespec='minutes'), cities=meta), open(out / 'mgcities.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
