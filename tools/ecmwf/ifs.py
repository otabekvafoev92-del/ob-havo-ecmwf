"""Osmon · ECMWF IFS open data, read directly from data.ecmwf.int (the official open-data server) — 0.1° first, 0.25° as the reserve.

  run, steps = latest_run(until_utc)                  the newest run whose files reach `until_utc` (and are published)
  F = points(run, steps, ['2t', 'tp'], [(lat, lon), …])  → {param: array [len(steps), len(points)]} at the nearest grid node
  z = orography(run, pts)                              model terrain height (m) at those nodes (from 'z' at step 0)

Only the byte ranges of the wanted fields are downloaded (from each file's .index). Parallel, with retries.
0.1°: …/ifs/0p1/oper/YYYYMMDDHH0000-{step}h-oper-fc-sfc.grib2 (00/12 runs 0–144 h by 3 h, then 6 h to 360 h; 06/18 runs 0–90 h by 3 h)
0.25°: …/ifs/0p25/oper/YYYYMMDDHH0000-{step}h-oper-fc.grib2 (the same steps)
"""
import datetime as dt, json, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests

BASE = 'https://data.ecmwf.int/forecasts'
# the official mirrors of ECMWF Open Data (the same files, the same paths): used only when data.ecmwf.int does not answer (the owner, 24.12.2026)
MIRRORS = [BASE, 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com',
           'https://storage.googleapis.com/ecmwf-open-data']
SOURCE = {}     # (run, res) → the base the run's index came from: its fields are read from the same place


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def url(run, step, res='0p1', base=None):
    tail = '-oper-fc-sfc' if res == '0p1' else '-oper-fc'
    return f"{base or SOURCE.get((run, res), BASE)}/{run:%Y%m%d}/{run:%H}z/ifs/{res}/oper/{run:%Y%m%d%H}0000-{step}h{tail}"


def all_steps(run):
    return list(range(0, 91, 3)) if run.hour in (6, 18) else list(range(0, 145, 3)) + list(range(150, 361, 6))


def latest_run(until_utc, now=None, res='0p1', from_utc=None):
    """the newest published run that covers from_utc (default: its own start) … until_utc"""
    now = now or dt.datetime.utcnow()
    run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 6)
    for _ in range(12):
        S = all_steps(run); a = max(0.0, ((from_utc or run) - run).total_seconds() / 3600); b = (until_utc - run).total_seconds() / 3600
        st = []
        if b <= S[-1]:
            lo = max(x for x in S if x <= a); hi = min(x for x in S if x >= b); st = [x for x in S if lo <= x <= hi]
        if st:
            r = requests.get(url(run, st[-1], res) + '.index', timeout=60)
            if r.ok and r.text.strip(): return run, st
            log(res, 'not yet published:', f'{run:%Y-%m-%d %H}z')
        run -= dt.timedelta(hours=6)
    raise RuntimeError(f'no ECMWF IFS {res} run covers until {until_utc}')


_grid = {}


def _decode(msg, pts):
    import eccodes
    g = eccodes.codes_new_from_message(msg)
    try:
        ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
        la1, la2 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'latitudeOfLastGridPointInDegrees')
        lo1, dlo = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'iDirectionIncrementInDegrees')
        key = (ni, nj, la1, la2, lo1, dlo, tuple(pts))
        if key not in _grid:
            lats = np.linspace(la1, la2, nj); lons = (lo1 + dlo * np.arange(ni)) % 360
            _grid[key] = np.array([np.argmin(np.abs(lats - la)) * ni + np.argmin(np.abs(lons - lo % 360)) for la, lo in pts])
        return eccodes.codes_get_values(g)[_grid[key]]
    finally: eccodes.codes_release(g)


def _index(run, step, res):
    """the step's index: data.ecmwf.int first (retried: a dropped connection is not a missing run), then the official mirrors"""
    last = None
    for base in ([SOURCE[(run, res)]] if (run, res) in SOURCE else []) + [b for b in MIRRORS if b != SOURCE.get((run, res))]:
        for k in range(4 if base == BASE else 2):
            try:
                r = requests.get(url(run, step, res, base) + '.index', timeout=60)
                if r.ok and r.text.strip():
                    if (run, res) not in SOURCE: SOURCE[(run, res)] = base; base != BASE and log('ECMWF mirror in use:', base)
                    out = {}
                    for e in map(json.loads, filter(str.strip, r.text.splitlines())):   # surface fields by name; pressure levels as «u@850» (Wind Engine 7.0)
                        if e.get('levtype') == 'sfc': out[e['param']] = e
                        elif e.get('levtype') == 'pl' and e.get('levelist'): out[f"{e['param']}@{e['levelist']}"] = e
                    return out
                last = RuntimeError(f'{base}: HTTP {r.status_code}')
                if r.status_code == 404: break   # not on this server (yet): the next one
            except requests.RequestException as ex: last = ex
            time.sleep(5 * (k + 1))
    raise RuntimeError(f'index unavailable everywhere: {run:%Y-%m-%d %H}z step {step} {res}: {last}')


def _field(run, step, res, e):
    for k in range(5):
        try:
            r = requests.get(url(run, step, res) + '.grib2', headers={'Range': f"bytes={e['_offset']}-{e['_offset'] + e['_length'] - 1}"}, timeout=180)
            if r.status_code in (200, 206): return r.content
        except requests.RequestException: pass
        time.sleep(5 * (k + 1))
    raise RuntimeError(f"download failed: {e.get('param')} step {step}")


def points(run, steps, params, pts, res='0p1', alias=None):
    """{param: [len(steps) × len(pts)]}; alias maps a wanted name to alternatives (e.g. {'10fg': ['10fg', '10fg3']}); a missing field → NaN"""
    alias = alias or {}
    idx = dict(zip(steps, ThreadPoolExecutor(8).map(lambda s: _index(run, s, res), steps)))
    jobs = []
    for i, s in enumerate(steps):
        for p in params:
            e = next((idx[s][q] for q in alias.get(p, [p]) if q in idx[s]), None)
            if e: jobs.append((i, s, p, e))
    out = {p: np.full((len(steps), len(pts)), np.nan) for p in params}

    def one(j):
        i, s, p, e = j; return i, p, _decode(_field(run, s, res, e), pts)
    for i, p, v in ThreadPoolExecutor(8).map(one, jobs): out[p][i] = v
    return out


def orography(run, pts, res='0p1'):
    e = _index(run, 0, res).get('z')
    return _decode(_field(run, 0, res, e), pts) / 9.80665 if e else None
