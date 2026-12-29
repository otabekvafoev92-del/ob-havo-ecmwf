"""Osmon video forecasts · the automatic chain around fetch.py and render.py.

  python3 tools/radar/live.py check  OUT_ENV        → is there an ECMWF run newer than the published films? (new=yes|no, run=…)
  python3 tools/radar/live.py validate DIR          → every film is there and correct, else exit 1 (the published set then stays as it is)

One dataset per run: fetch.py downloads the fields once, render.py draws every language from it (localised templates only).
The published set lives on the branch «radar-live» (uz/<layer>_<period>_<lang>.mp4 + uz/video.json). It is replaced only after
`validate` passes, so a failed build always leaves the last correct films — with their own run date — in the bot."""
import datetime as dt, json, os, pathlib, subprocess, sys, time, urllib.request

R = pathlib.Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'osmon')]
LAYERS, PERIODS, LANGS = ['temp', 'precip', 'cloud', 'wind'], ['72h', '7d', '14d'], ['uz']   # + the 10 m wind (the owner, 29.12.2026)   # Uzbek films only (the owner, 24.12.2026)
SECONDS = {'48h': 25.0, '72h': 25.0, '7d': 31.7, '14d': 46.0}
FILMS = [(k, p) for k in LAYERS for p in PERIODS] + [('fog', '48h')]   # 13 Uzbek films: 4 layers × 3 periods + fog 48 h
LIVE = 'https://raw.githubusercontent.com/{}/radar-live/uz/video.json'


def published(run, step, res):
    """is this step of this run on the open-data server? retried: one dropped or throttled request must not hide a whole run"""
    import requests, ifs
    for base in ifs.MIRRORS:   # data.ecmwf.int, then the official mirrors: a network error is never read as «no run»
        for k in range(3 if base == ifs.BASE else 1):
            try:
                r = requests.head(ifs.url(run, step, res, base) + '.index', timeout=40, allow_redirects=True)
                if r.status_code == 200: return True
                if r.status_code == 404 and base == ifs.BASE: return False   # the main server answered: not published yet
                break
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
    try: J = json.load(urllib.request.urlopen(LIVE.format(os.environ.get('GITHUB_REPOSITORY', 'otabekvafoev92-del/ob-havo-ecmwf')), timeout=30)); old, ores, made = J.get('run'), J.get('res'), J.get('made')
    except Exception: old = ores = made = None
    force = os.environ.get('FORCE') == 'yes'
    stale = made is not None and (now - dt.datetime.fromisoformat(made.replace('Z', ''))).total_seconds() > 12 * 3600   # no new run: the films restart at the current hour
    go = force or old is None or new > old or (new == old and ores == '0p25' and res == '0p1') or (new == old and stale)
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


WORLD = ['world', 'europe', 'asia', 'eurasia']   # + Eurasia (the owner, 29.12.2026)
WLIVE = 'https://raw.githubusercontent.com/{}/world-live/world/video.json'


def check_world(out_env):
    """the world films: the newest 00/12 UTC run complete at 0.25° (one global dataset for the three territories)"""
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); run0 = now.replace(minute=0, second=0, microsecond=0); run0 -= dt.timedelta(hours=run0.hour % 12)
    run = next((r for r in (run0 - dt.timedelta(hours=12 * k) for k in range(3)) if published(r, 192, '0p25') and published(r, 6, '0p25')), None)
    if run is None:
        print('no complete 0.25° run: the published films stay', flush=True)
        with open(out_env, 'a') as f: f.write('new=no\n')
        return
    try: J = json.load(urllib.request.urlopen(WLIVE.format(os.environ.get('GITHUB_REPOSITORY', 'otabekvafoev92-del/ob-havo-ecmwf')), timeout=30)); old, made = J.get('run'), J.get('made')
    except Exception: old = made = None
    stale = made is not None and (now - dt.datetime.fromisoformat(made.replace('Z', ''))).total_seconds() > 12 * 3600
    new = f'{run:%Y-%m-%dT%H:%MZ}'; go = os.environ.get('FORCE') == 'yes' or old is None or new > old or (new == old and stale)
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
                if abs(sec - (f.get('seconds') or 32.0)) > 0.6: bad.append(f'{t}/{p.name}: {sec:.1f} s')
    for b in bad: print('FAIL', b, flush=True)
    if bad: sys.exit(1)
    print(f'all {len(WORLD) * len(LAYERS)} world films correct', flush=True)


NOMINAL = {'48h': 48, '72h': 72, '7d': 168, '14d': 336}


def film_ok(d, f, langs, seconds, hours=None, run=None, terr='uz'):
    """the problems of ONE film (record f of video.json in folder d): the data (steps, accumulation, period, the run) and each MP4
    (decodes whole without an error, codec, size, 1920×1080 at 30 fps, length, frame count, sound, and its own territory / film / language / run)"""
    bad = []
    if run and f.get('run') != run: bad.append(f'run {f.get("run")} ≠ the set\'s {run}')
    if f.get('hours', 0) < NOMINAL.get(f.get('per'), 0) - 3: bad.append(f'period {f.get("hours")} h of {NOMINAL[f["per"]]}')
    if f.get('steps') != f.get('want'): bad.append(f'{f.get("steps")} of {f.get("want")} steps')
    if not f.get('gaps_ok') or not f.get('acc_ok'): bad.append('uneven steps / accumulation')
    if f.get('missing_steps'): bad.append(f'steps without data {f["missing_steps"]}')
    if hours and f.get('hours') != hours: bad.append(f'{f.get("hours")} h')
    for L in langs:
        p = d / f'{f["kind"]}_{f["per"]}_{L}.mp4'
        if not p.exists(): bad.append(f'{p.name} missing'); continue
        mb = p.stat().st_size / 1e6
        if not 0.2 < mb < 19.5: bad.append(f'{p.name}: {mb:.1f} MB')
        try:
            s_, sec = probe(p)
            if (s_['codec_name'], s_['width'], s_['height'], s_['r_frame_rate']) != ('h264', 1920, 1080, '30/1'): bad.append(f'{p.name}: {s_}')
            if abs(sec - (f.get('seconds') or seconds)) > 0.6: bad.append(f'{p.name}: {sec:.1f} s of {f.get("seconds") or seconds}')
            au = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip()
            if au != 'aac': bad.append(f'{p.name}: no sound')
            nfr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip()
            if f.get('frames') and nfr != str(f['frames']): bad.append(f'{p.name}: {nfr} frames of {f["frames"]}')
            tag = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format_tags=comment', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip()
            want_tag = f'osmon;terr={terr};kind={f["kind"]};per={f["per"]};lang={L};run={f.get("run")}'
            if tag != want_tag: bad.append(f'{p.name}: identity «{tag}» ≠ «{want_tag}»')
            dec = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-f', 'null', '-'], capture_output=True, text=True)
            if dec.returncode or dec.stderr.strip(): bad.append(f'{p.name}: decode errors {dec.stderr.strip()[:120]}')
        except Exception as ex: bad.append(f'{p.name}: {ex}')
    return bad


def assemble(d, want, langs, seconds, hours=None, terr='uz'):
    """the whole new set or nothing (the owner, 25.12.2026): every film of ONE run must pass film_ok; any failure → exit 1, the published
    set stays untouched (no mixing of runs inside a set) and the workflow retries later. Returns the report lines."""
    d = pathlib.Path(d); J = json.load(open(d / 'video.json')); run = J.get('run')
    new = {(f['kind'], f['per']): f for f in J['films']}; report, failed = [], 0
    for key in want:
        f = new.get(key); bad = ['not built'] if f is None else film_ok(d, f, langs, seconds(key[1]), hours, run, terr)
        report.append(f'{terr} {key[0]} {key[1]}: ' + ('✓' if not bad else 'FAILED ' + '; '.join(bad))); failed += bool(bad)
    for r in report: print(r, flush=True)
    def nonan(o):   # NaN is not JSON: the bot must always be able to read video.json
        if isinstance(o, float): return o if o == o and abs(o) != float('inf') else None
        if isinstance(o, dict): return {k: nonan(v) for k, v in o.items()}
        if isinstance(o, list): return [nonan(v) for v in o]
        return o
    J['report'] = report; json.dump(nonan(J), open(d / 'video.json', 'w'), ensure_ascii=False, indent=1, allow_nan=False)
    return failed


if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'assemble':      # live.py assemble NEW   (Uzbekistan: all 10 films or nothing)
        if assemble(a[2], FILMS, LANGS, lambda per: SECONDS[per]): print('::error::the new Uzbekistan set failed its checks — the published set stays', flush=True); sys.exit(1)
    elif a[1] == 'assemble_world':   # live.py assemble_world NEW   (all 18 films of the three territories, one run, or nothing)
        runs = {json.load(open(pathlib.Path(a[2]) / t / 'video.json')).get('run') for t in WORLD}
        n = sum(assemble(pathlib.Path(a[2]) / t, [(k, '7d') for k in LAYERS], ['uz'], lambda per: 32.0, 168, t) for t in WORLD)   # Uzbek films only (25.12.2026); length from each film's record
        if n or len(runs) != 1: print(f'::error::the new world set failed its checks ({n} films, runs {runs}) — the published set stays', flush=True); sys.exit(1)
    else: {'check': check, 'validate': validate, 'check_world': check_world, 'validate_world': validate_world}[a[1]](a[2])
