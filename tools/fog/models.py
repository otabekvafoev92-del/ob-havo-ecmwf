"""Fog: the COMPARISON models, each kept in its own field (never averaged with IFS):
  · NOAA GFS 0.25° (AWS open data, NOAA): VIS at the surface — a direct visibility forecast, every 3 h.
  · ECMWF AIFS single 0.25° (data.ecmwf.int): no visibility — the same fog-risk estimate as for IFS (2 m T, Td, 10 m wind), every 6 h only.
Both are put on the 0.1° display grid (bilinear) — for drawing only; their native grid and step go with them (meta).

  python models.py DIR --start 2026-12-23T08:00   → DIR/gfs.npz (VIS[9], m; times), DIR/aifs.npz (V[9] with NaN where AIFS has no step), DIR/models.json
"""
import argparse, datetime as dt, json, pathlib, sys, time
import numpy as np, requests

LON = np.arange(55.8, 73.31, 0.1); LAT = np.arange(37.0, 45.71, 0.1); TZ = 5
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def decode(msg):
    import eccodes
    g = eccodes.codes_new_from_message(msg)
    try:
        ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
        la1, la2 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'latitudeOfLastGridPointInDegrees')
        lo1, dlo = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'iDirectionIncrementInDegrees')
        v = eccodes.codes_get_values(g).reshape(nj, ni)
    finally: eccodes.codes_release(g)
    lats = np.linspace(la1, la2, nj); lons = (lo1 + dlo * np.arange(ni)) % 360
    if lats[0] > lats[-1]: lats, v = lats[::-1], v[::-1]
    o = np.argsort(lons); lons, v = lons[o], v[:, o]   # a grid that starts at −180° (AIFS) is put in 0…360 order
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((lats, lons), v, bounds_error=False, fill_value=np.nan)
    LA, LO = np.meshgrid(LAT, LON % 360, indexing='ij')
    return f(np.stack([LA, LO], -1)).astype(np.float32)


def rng(url, off, ln):
    for k in range(5):
        try:
            r = requests.get(url, headers=dict(UA, Range=f'bytes={off}-{off + ln - 1}'), timeout=180)
            if r.status_code in (200, 206): return r.content
        except requests.RequestException: pass
        time.sleep(5 * (k + 1))
    raise RuntimeError('download failed ' + url)


# ---------------------------------------------------------------- GFS
def gfs(s_utc):
    base = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com'
    now = dt.datetime.utcnow(); run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 6)
    for _ in range(8):
        a = int((s_utc - run).total_seconds() // 3600)
        if a >= 0 and a % 3 == 0 and a + 24 <= 384:
            st = list(range(a, a + 25, 3)); u = lambda f: f"{base}/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{f:03d}"
            if requests.head(u(st[-1]) + '.idx', headers=UA, timeout=60).ok: break
        run -= dt.timedelta(hours=6)
    else: raise RuntimeError('no GFS run covers the period')
    out = []
    def one(f):
        idx = requests.get(u(f) + '.idx', headers=UA, timeout=60).text.splitlines()
        i = next(k for k, l in enumerate(idx) if ':VIS:surface:' in l); off = int(idx[i].split(':')[1]); end = int(idx[i + 1].split(':')[1])
        return decode(rng(u(f), off, end - off))
    from concurrent.futures import ThreadPoolExecutor
    out = list(ThreadPoolExecutor(6).map(one, st))
    return np.array(out), dict(model='NOAA GFS', grid='0.25°', step='3 h', run=f'{run:%Y-%m-%dT%H}:00Z', steps=st, param='VIS (surface), m')


# ---------------------------------------------------------------- AIFS
def aifs(s_utc):
    base = 'https://data.ecmwf.int/forecasts'
    now = dt.datetime.utcnow(); run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 6)
    u = lambda r, f: f"{base}/{r:%Y%m%d}/{r:%H}z/aifs-single/0p25/oper/{r:%Y%m%d%H}0000-{f}h-oper-fc"
    for _ in range(8):
        a = (s_utc - run).total_seconds() / 3600
        if a >= 0:
            st = [f for f in range(0, 361, 6) if a - 6 < f <= a + 24 + 6]
            if requests.head(u(run, st[-1]) + '.index', headers=UA, timeout=60).ok: break
        run -= dt.timedelta(hours=6)
    else: raise RuntimeError('no AIFS run covers the period')
    F = {}
    def one(f):
        idx = {e['param']: e for e in map(json.loads, filter(str.strip, requests.get(u(run, f) + '.index', headers=UA, timeout=60).text.splitlines())) if e.get('levtype') == 'sfc'}
        return {p: decode(rng(u(run, f) + '.grib2', idx[p]['_offset'], idx[p]['_length'])) for p in ('2t', '2d', '10u', '10v', 'lcc') if p in idx}
    from concurrent.futures import ThreadPoolExecutor
    F = dict(zip(st, ThreadPoolExecutor(6).map(one, st)))
    a = (s_utc - run).total_seconds() / 3600; V = np.full((9, len(LAT), len(LON)), np.nan, np.float32); have = []
    for k in range(9):
        f = a + 3 * k
        if f in F:   # only the model's own 6-hourly steps: nothing in between is invented
            T, Td = F[f]['2t'] - 273.15, np.minimum(F[f]['2d'] - 273.15, F[f]['2t'] - 273.15)
            es = lambda x: 6.112 * np.exp(17.62 * x / (243.12 + x)); RH = np.clip(100 * es(Td) / es(T), 1, 100); w = np.hypot(F[f]['10u'], F[f]['10v'])
            v = 1609.34 * 6000 * (T - Td) / RH ** 1.75; v = v * np.where(w > 3, 1 + (w - 3), 1); V[k] = np.clip(v, 30, 20000); have.append(k)
    return V, dict(model='ECMWF AIFS', grid='0.25°', step='6 h', run=f'{run:%Y-%m-%dT%H}:00Z', steps=st, times=have, param='fog-risk estimate from 2 m T, Td, 10 m wind (no visibility in AIFS)')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--start', required=True); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); s_utc = dt.datetime.fromisoformat(a.start) - dt.timedelta(hours=TZ); meta = {}
    try: G, m = gfs(s_utc); np.savez_compressed(out / 'gfs.npz', VIS=G); meta['gfs'] = m; log('GFS', m['run'], 'min VIS', float(np.nanmin(G)))
    except Exception as e: log('GFS unavailable:', e)
    try: A, m = aifs(s_utc); np.savez_compressed(out / 'aifs.npz', V=A); meta['aifs'] = m; log('AIFS', m['run'], 'times', m['times'])
    except Exception as e: log('AIFS unavailable:', e)
    json.dump(meta, open(out / 'models.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
