"""Osmon video forecasts · the automatic chain around fetch.py and render.py.

  python3 tools/radar/live.py check  OUT_ENV        → is there an ECMWF run newer than the published films? (new=yes|no, run=…)
  python3 tools/radar/live.py validate DIR          → every film is there and correct, else exit 1 (the published set then stays as it is)

One dataset per run: fetch.py downloads the fields once, render.py draws every language from it (localised templates only).
The published set lives on the branch «radar-live» (uz/<layer>_<period>_<lang>.mp4 + uz/video.json). It is replaced only after
`validate` passes, so a failed build always leaves the last correct films — with their own run date — in the bot."""
import datetime as dt, json, os, pathlib, subprocess, sys, time, urllib.request

R = pathlib.Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'osmon')]
LAYERS, PERIODS, LANGS = ['temp', 'precip', 'cloud'], ['72h', '7d', '14d'], ['uz']   # Uzbek films only (the owner, 24.12.2026)
SECONDS = {'48h': 25.0, '72h': 25.0, '7d': 31.7, '14d': 46.0}
FILMS = [(k, p) for k in LAYERS for p in PERIODS] + [('fog', '48h')]   # 10 Uzbek films: 3 layers × 3 periods + fog 48 h
LIVE = 'https://raw.githubusercontent.com/{}/radar-live/uz/video.json'


def published(run, step, res):
    """is this step of this run on the open-data server? retried: one dropped or throttled request must not hide a whole run"""
    import requests, ifs
    for k in range(4):
        try:
            r = requests.head(ifs.url(run, step, res) + '.index', timeout=40, allow_redirects=True)
            if r.status_code == 200: return True
            if r.status_code == 404: return False
        except requests.RequestException: pass
        time.sleep(15 * (k + 1))
    return False


def choose(now):
    """the newest 00/12 UTC run complete to 360 h that can still fill the 14-day film (≤ 22 h old at the check): 0.1° first, else 0.25°"""
    run0 = now.replace(minute=0, second=0, microsecond=0); run0 -= dt.timedelta(hours=run0.hour % 12)
    for res in ('0p1', '0p25'):            # 0.1° whenever a young enough 0.1° run exists (its files come later than 0.25°)
        for k in range(3):
            run = run0 - dt.timedelta(hours=12 * k)
            if now - run > dt.timedelta(hours=22): break   # the film starts after fetch (~40 min): 360 h − age must keep 56 six-hour steps
            if published(run, 360, res) and published(run, 3, res): return run, res
            print(f'{run:%Y-%m-%d %H}z {res}: not complete yet', flush=True)
    return None, None


def check(out_env):
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    run, res = choose(now)
    if run is None:
        print('no complete run young enough for a full 14-day film: the published films stay', flush=True)
        with open(out_env, 'a') as f: f.write('new=no\n')
        return
    new = f'{run:%Y-%m-%dT%H:%MZ}'
    try: J = json.load(urllib.request.urlopen(LIVE.format(os.environ.get('GITHUB_REPOSITORY', 'otabekvafoev92-del/ob-havo-ecmwf')), timeout=30)); old, ores = J.get('run'), J.get('res')
    except Exception: old = ores = None
    force = os.environ.get('FORCE') == 'yes'
    go = force or old is None or new > old or (new == old and ores == '0p25' and res == '0p1')   # the same run at 0.1° replaces 0.25°
    print(f'newest complete run {new} ({res}), published {old} → {"build" if go else "nothing to do"}', flush=True)
    with open(out_env, 'a') as f: f.write(f'new={"yes" if go else "no"}\nrun={new}\nres={res}\n')


def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name,width,height,r_frame_rate,pix_fmt:format=duration',
                        '-of', 'json', str(p)], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout); s = j['streams'][0]; return s, float(j['format']['duration'])


def validate(d):
    d = pathlib.Path(d); bad = []
    J = json.load(open(d / 'video.json')); films = {(f['kind'], f['per']): f for f in J['films']}
    exp_grid = {'0p1': 0.1, '0p25': 0.25}.get(J['res'])
    for k, per in FILMS:
        if True:
            f = films.get((k, per))
            if not f: bad.append(f'{k} {per}: no record'); continue
            if f['steps'] != f['want']: bad.append(f'{k} {per}: {f["steps"]} of {f["want"]} model steps')
            if not f['gaps_ok']: bad.append(f'{k} {per}: uneven time steps')
            if not f['acc_ok']: bad.append(f'{k} {per}: wrong accumulation interval')
            if f['missing_steps']: bad.append(f'{k} {per}: steps without data {f["missing_steps"]}')
            if exp_grid is None or abs(f['grid_deg'] - exp_grid) > 1e-3: bad.append(f'{k} {per}: grid {f["grid_deg"]}° for {J["res"]}')
            for L in LANGS:
                p = d / f'{k}_{per}_{L}.mp4'
                if not p.exists(): bad.append(f'{p.name}: missing'); continue
                mb = p.stat().st_size / 1e6
                if not 0.2 < mb < 19.5: bad.append(f'{p.name}: {mb:.1f} MB')
                s, sec = probe(p)
                if (s['codec_name'], s['width'], s['height'], s['r_frame_rate'], s['pix_fmt']) != ('h264', 1920, 1080, '30/1', 'yuv420p'):
                    bad.append(f'{p.name}: {s}')
                au = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip()
                if au != 'aac': bad.append(f'{p.name}: no sound track')
                if abs(sec - SECONDS[per]) > 0.6: bad.append(f'{p.name}: {sec:.1f} s instead of {SECONDS[per]} s')
    print(f'run {J["run"]} {J["res"]}: {len(FILMS) * len(LANGS)} films checked', flush=True)
    for b in bad: print('FAIL', b, flush=True)
    if bad: sys.exit(1)
    print(f'all {len(FILMS) * len(LANGS)} films correct', flush=True)


WORLD = ['world', 'europe', 'asia']
WLIVE = 'https://raw.githubusercontent.com/{}/world-live/world/video.json'


def check_world(out_env):
    """the world films: the newest 00/12 UTC run complete at 0.25° (one global dataset for the three territories)"""
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); run0 = now.replace(minute=0, second=0, microsecond=0); run0 -= dt.timedelta(hours=run0.hour % 12)
    run = next((r for r in (run0 - dt.timedelta(hours=12 * k) for k in range(3)) if published(r, 192, '0p25') and published(r, 6, '0p25')), None)
    if run is None:
        print('no complete 0.25° run: the published films stay', flush=True)
        with open(out_env, 'a') as f: f.write('new=no\n')
        return
    try: old = json.load(urllib.request.urlopen(WLIVE.format(os.environ.get('GITHUB_REPOSITORY', 'otabekvafoev92-del/ob-havo-ecmwf')), timeout=30)).get('run')
    except Exception: old = None
    new = f'{run:%Y-%m-%dT%H:%MZ}'; go = os.environ.get('FORCE') == 'yes' or old is None or new > old
    print(f'newest 0.25° run {new}, published {old} → {"build" if go else "nothing to do"}', flush=True)
    with open(out_env, 'a') as f: f.write(f'new={"yes" if go else "no"}\nrun={new}\nres=0p25\n')


def validate_world(d):
    d = pathlib.Path(d); bad = []
    for t in WORLD:
        J = json.load(open(d / t / 'video.json')); films = {f['kind']: f for f in J['films']}
        for k in LAYERS:
            f = films.get(k)
            if not f: bad.append(f'{t} {k}: no record'); continue
            if f['steps'] != f['want'] or f['hours'] != 168: bad.append(f'{t} {k}: {f["steps"]}/{f["want"]} steps, {f["hours"]} h')
            if not f['gaps_ok'] or not f['acc_ok'] or f['missing_steps']: bad.append(f'{t} {k}: steps / intervals / missing {f["missing_steps"]}')
            for L in ('uz', 'ru'):
                p = d / t / f'{k}_7d_{L}.mp4'
                if not p.exists(): bad.append(f'{p}: missing'); continue
                mb = p.stat().st_size / 1e6; s_, sec = probe(p)
                if not 0.2 < mb < 19.5: bad.append(f'{p.name}: {mb:.1f} MB')
                if (s_['codec_name'], s_['width'], s_['height'], s_['r_frame_rate']) != ('h264', 1920, 1080, '30/1'): bad.append(f'{p.name}: {s_}')
                if abs(sec - 32.0) > 0.6: bad.append(f'{t}/{p.name}: {sec:.1f} s')
    for b in bad: print('FAIL', b, flush=True)
    if bad: sys.exit(1)
    print('all 18 world films correct', flush=True)


if __name__ == '__main__':
    {'check': check, 'validate': validate, 'check_world': check_world, 'validate_world': validate_world}[sys.argv[1]](sys.argv[2])
