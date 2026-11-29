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


def video(job):
    """One city in one language: the frames from the page, then the music, → mg_<id>_<lang>.mp4"""
    cid, L, data, out = job
    from playwright.sync_api import sync_playwright
    import music
    tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir()
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1920, 'height': 1080})
        pg.goto((ROOT / 'tools' / 'mgram_h.html').as_uri()); pg.wait_for_timeout(1500)
        n = pg.evaluate('d => window.init(d)', data)
        for k in range(n):
            pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k:05d}.jpg'), type='jpeg', quality=90)
        br.close()
    secs = n / 25; music.write(tmp / 'm.wav', music.make_calm(secs) * 0.8)
    dst = pathlib.Path(out) / f'mg_{cid}_{L}.mp4'; part = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '25', '-i', str(fr / '%05d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '128k', '-shortest', str(part)], check=True)
    part.rename(dst); shutil.rmtree(tmp, ignore_errors=True); return dst.name


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); fake = '--fake' in sys.argv
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    jobs, meta = [], []
    G = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']['UZ']['rings']
    UZ = [[[round(x, 2), round(y, 2)] for x, y in r[::2]] for r in G if len(r) > 20]  # the country's outline (every 2nd point) for the small map
    TW = [[c[0], c[3], c[4]] for c in CITIES]
    A1 = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']  # the regions, for the map's lines and the city's region
    ADM = [dict(c=[sum(x for r in a['r'] for x, _ in r) / max(1, sum(len(r) for r in a['r'])), sum(y for r in a['r'] for _, y in r) / max(1, sum(len(r) for r in a['r']))],
                r=[[[round(x, 2), round(y, 2)] for x, y in r] for r in a['r']]) for a in A1]
    for cid, uz, ru, la, lo in CITIES:
        if only and cid != only: continue
        try: P = M.place(dict(lat=la, lon=lo, elev=None), fake)
        except Exception as e: print('skip', cid, e, flush=True); continue
        for L in ('uz', 'ru'):
            days = [f"{M.WD[L][dt.date.fromisoformat(d).weekday()]} {int(d[8:10])}" for d in dict.fromkeys(t[:10] for t in P['time'])]
            jobs.append((cid, L, dict(lang=L, name=uz if L == 'uz' else ru, days=days, uz=UZ, adm=ADM, towns=TW, cid=cid, lat=la, lon=lo, **{k: P[k] for k in ('time', 't', 'td', 'ws', 'wg', 'wd', 'code', 'pr', 'sn', 'p', 'fz', 'clouds')}), str(out)))
        meta.append(dict(id=cid, uz=uz, ru=ru, lat=la, lon=lo)); time.sleep(1.2)
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(video, jobs): print('done', r, flush=True)
    json.dump(dict(made=(dt.datetime.utcnow() + dt.timedelta(hours=5)).isoformat(timespec='minutes'), cities=meta), open(out / 'mgcities.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
