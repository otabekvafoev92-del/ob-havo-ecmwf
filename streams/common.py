"""Shared code of the point-forecast streams: ECMWF IFS HRES open data (0.1° ≈ 9 km since 20.10.2026, 0.25° as the fallback),
CC BY 4.0, no key. Each stream (wind, precip, clouds, temp) downloads only its own fields and keeps only the values at our points."""
import json, math, pathlib, re, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
ECM = 'https://storage.googleapis.com/ecmwf-open-data'
ALT = 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'
S = requests.Session(); S.headers['User-Agent'] = 'osmon-points/1.0 (github.com/otabekvafoev92-del/ob-havo-ecmwf)'
LEV = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200]
STEPS_A = list(range(0, 145, 3))            # every run: 3-hourly to 144 h
STEPS_B = list(range(150, 361, 6))          # 00 and 12 UTC only: 6-hourly to 360 h


def log(*a): print(dt.datetime.utcnow().strftime('%H:%M:%S'), *a, flush=True)


def points():
    """[(id, lat, lon, elevation or None)]: the 14 places of the channel + Chimgan (elevation → temperature correction)."""
    import ast  # read the list from the source (importing tools/climate.py would pull in matplotlib)
    src = (ROOT / 'tools' / 'lfl.py').read_text()
    P = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'P')  # (id, ru, uz, lat, lon, iso)
    out = [(p[0], p[3], p[4], None) for p in P]
    out.append(('chimgan', 41.53, 70.03, 1600))
    g = json.loads((ROOT / 'prob' / 'geo_admin.json').read_text())['UZ']['adm2']  # the 14 districts of Tashkent (centres) for the 48-hour city video
    for a in g:
        if 41.15 < a['c'][1] < 41.45 and 69.05 < a['c'][0] < 69.45: out.append(('tk_' + re.sub(r'\W+', '', a['name']['en']).lower(), round(a['c'][1], 3), round(a['c'][0], 3), None))
    for m in json.loads((ROOT / 'prob' / 'world_mountains.json').read_text()):  # the world's mountains (summit height → temperature correction)
        out.append(('mt_' + m['id'], m['lat'], m['lon'], m['elev']))
    for m in json.loads((ROOT / 'prob' / 'uz_mountains.json').read_text()):  # the mountains of Uzbekistan
        out.append(('mt_uz_' + m['id'], m['lat'], m['lon'], m['elev']))
    return out


def get(url, rng=None, tries=5):
    for a in range(tries):
        u = url if a < 2 else ALT + url[len(ECM):]  # the Google copy first, then AWS
        try:
            r = S.get(u, headers={'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {}, timeout=90)
            if r.status_code in (200, 206): return r.content
            if r.status_code != 404: log('http', r.status_code, u)
        except requests.RequestException as e:
            log('net', e)
        time.sleep(1.5 * (a + 1))
    return None


def base(run, step, res):
    d, h = run.strftime('%Y%m%d'), run.strftime('%H')
    return f'{ECM}/{d}/{h}z/ifs/{res}/oper/{d}{h}0000-{step}h-oper-fc'


def layout(run, step, only=None):
    """Which files hold the step: 0.1° (separate -sfc and -pl files) or the combined 0.25° one. → {'res', 'sfc', 'pl'} or None."""
    if only in (None, '0p1'):
        b = base(run, step, '0p1')
        if get(b + '-sfc.index', tries=2): return dict(res='0p1', sfc=b + '-sfc', pl=b + '-pl')
    if only in (None, '0p25'):
        b = base(run, step, '0p25')
        if get(b + '.index', tries=2): return dict(res='0p25', sfc=b, pl=b)
    return None


def find_run(need_long=False, now=None):
    """The newest run with every 3-hourly step (144 h) already out, at 0.1° (≈9 km; it comes ~2 h after the 0.25° copy); only when no 0.1° run
    of the last 30 h is complete does the 0.25° one serve. need_long → 00/12 UTC runs only (they go on to 360 h)."""
    now = now or dt.datetime.utcnow()
    t = now.replace(minute=0, second=0, microsecond=0); t -= dt.timedelta(hours=t.hour % 6)
    for want in ('0p1', '0p25'):
        for k in range(6 if want == '0p1' else 10):
            r = t - dt.timedelta(hours=6 * k)
            if need_long and r.hour % 12: continue
            lay = layout(r, 360 if need_long else 144, only=want)
            if lay: log('run', r.isoformat(), lay['res']); return r, lay['res']
    return None, None


def decode(buf):
    import eccodes
    h = eccodes.codes_new_from_message(buf)
    try:
        Ni, Nj = eccodes.codes_get(h, 'Ni'), eccodes.codes_get(h, 'Nj')
        g = dict(Ni=Ni, Nj=Nj, lo1=eccodes.codes_get(h, 'longitudeOfFirstGridPointInDegrees'), la1=eccodes.codes_get(h, 'latitudeOfFirstGridPointInDegrees'),
                 di=eccodes.codes_get(h, 'iDirectionIncrementInDegrees'), dj=eccodes.codes_get(h, 'jDirectionIncrementInDegrees'),
                 v=eccodes.codes_get_values(h).astype(np.float32).reshape(Nj, Ni))
    finally:
        eccodes.codes_release(h)
    return g


def sample(g, lat, lon):
    """Bilinear value of the grid at the point."""
    fx = ((lon - g['lo1']) % 360) / g['di']; fy = (g['la1'] - lat) / g['dj']
    ix, iy = int(math.floor(fx)), int(math.floor(fy)); ax, ay = fx - ix, fy - iy
    x0, x1 = ix % g['Ni'], (ix + 1) % g['Ni']; y0, y1 = min(max(iy, 0), g['Nj'] - 1), min(max(iy + 1, 0), g['Nj'] - 1)
    v = g['v']
    return float((v[y0, x0] * (1 - ax) + v[y0, x1] * ax) * (1 - ay) + (v[y1, x0] * (1 - ax) + v[y1, x1] * ax) * ay)


def fetch_step(run, res, step, want_sfc, want_pl, levels, pts):
    """{key: [value per point]} for one step; key is 'param' (surface) or 'param@level'. Missing → None."""
    out = {}
    lay = layout(run, step, only=res)
    if not lay: return out
    for kind, want in (('sfc', want_sfc), ('pl', want_pl)):
        if not want: continue
        idx = get(lay[kind] + '.index')
        if not idx: continue
        for line in idx.decode().strip().split('\n'):
            x = json.loads(line); p, lt = x.get('param'), x.get('levtype')
            if p not in want or lt != ('sfc' if kind == 'sfc' else 'pl'): continue
            lv = int(x['levelist']) if lt == 'pl' else None
            if lt == 'pl' and lv not in levels: continue
            buf = get(lay[kind] + '.grib2', rng=(x['_offset'], x['_offset'] + x['_length'] - 1))
            if not buf: continue
            if p in ('10fg3', '10fg6'): p = '10fg'  # the gust's maximum over 3 h (93–144 h) or 6 h (after) has its own name in the files
            g = decode(buf); out[p if lv is None else f'{p}@{lv}'] = [sample(g, la, lo) for _, la, lo, _ in pts]
    return out


def block(run, res, steps, want_sfc, want_pl, levels, pts):
    jobs = [(run, res, st, want_sfc, want_pl, levels, pts) for st in steps]
    with ThreadPoolExecutor(6) as ex: rows = list(ex.map(lambda a: fetch_step(*a), jobs))
    ok = [(st, r) for st, r in zip(steps, rows) if r]
    keys = sorted({k for _, r in ok for k in r})
    data = {p[0]: {k: [(r.get(k) or [None] * len(pts))[i] for _, r in ok] for k in keys} for i, p in enumerate(pts)}
    return dict(run=run.isoformat() + 'Z', res=res, steps=[st for st, _ in ok], data=data), len(keys)


def run_stream(name, want_sfc, want_pl, levels, outdir):
    """Block A: the newest run (3-hourly to 144 h, and to 168 h when it is 00/12 UTC). Block B (when A is 06/18 UTC): the newest 00/12 UTC run for 120–168 h,
    so that the 7-day series has no hole. Nothing is done when both runs are the ones already stored."""
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    pts = points()
    run, res = find_run()
    if not run: raise SystemExit('no complete run yet')
    runB = resB = None
    if run.hour % 12:
        runB, resB = find_run(need_long=True)
    ids = [run.isoformat() + 'Z', runB.isoformat() + 'Z' if runB else None, 'v5']  # v: the code's version (a change of it refetches the same runs)
    f = outdir / 'data.json'
    if f.exists():
        try:
            if json.loads(f.read_text()).get('runs') == ids: log('same runs, nothing to do'); return False
        except Exception: pass
    A, n = block(run, res, STEPS_A + ([] if run.hour % 12 else [150, 156, 162, 168]), want_sfc, want_pl, levels, pts)
    if len(A['steps']) < 40: raise SystemExit(f"too few steps downloaded: {len(A['steps'])}")
    blocks = [A]
    if runB:
        B, _ = block(runB, resB, [120, 126, 132, 138, 144] + list(range(150, 193, 6)), want_sfc, want_pl, levels, pts); blocks.append(B)
    meta = dict(model='ECMWF IFS HRES open data (CC BY 4.0)', stream=name, runs=ids, made=dt.datetime.utcnow().isoformat(timespec='seconds') + 'Z',
                points={p[0]: dict(lat=p[1], lon=p[2], elev=p[3]) for p in pts})
    f.write_text(json.dumps(dict(meta, blocks=blocks), separators=(',', ':')))
    log(name, 'ok', [(b['run'], b['res'], len(b['steps'])) for b in blocks], n, 'fields'); return True
