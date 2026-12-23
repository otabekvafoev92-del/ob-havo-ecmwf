"""Osmon «Туман и видимость» — the data: ECMWF IFS 0.1° open data (data.ecmwf.int), the latest run that covers the next 24 hours.

For the 24 hours from START (the publication hour, Tashkent time) it takes, over Uzbekistan and its neighbours (0.1° grid, see fog_video.LON/LAT):
  · the model's visibility ('vis'), if the open data carries it;
  · otherwise 2 m temperature and dew point and 10 m wind → a CALCULATED fog-risk visibility (labelled as an estimate everywhere):
        vis [m] = 1609 · 6000 · (T − Td) / RH^1.75        (the NOAA FSL / Doran relation, RH in %, T − Td in K)
    raised where the wind is ≥ 3 m/s (wind mixes fog away): × (1 + (w − 3)), and capped to 20 km.
Times between the 3-hourly steps are interpolated linearly in time (T, Td, wind first, then the visibility).
Nothing newer is ever claimed: the run's time goes with the data (meta.run) and onto every frame and caption.

  python fog_data.py out --start 2026-12-23T08:00   → out/fog_fields.npz (V: 25×lat×lon, m) + out/fog_meta.json
"""
import argparse, datetime as dt, io, json, pathlib, sys, time
import numpy as np, requests

BASE = 'https://data.ecmwf.int/forecasts'
LON = np.arange(55.8, 73.31, 0.1); LAT = np.arange(37.0, 45.71, 0.1)   # the same grid as fog_video
TZ = 5


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def url(run, step, kind):   # run: datetime UTC; kind: 'sfc'
    return f"{BASE}/{run:%Y%m%d}/{run:%H}z/ifs/0p1/oper/{run:%Y%m%d%H}0000-{step}h-oper-fc-{kind}"


def steps_for(run, s_utc):
    """the 3-hourly steps that cover s_utc … s_utc + 24 h, or None if the run is too short (06/18 runs: 90 h; 00/12: 144 h at 3 h)"""
    a = (s_utc - run).total_seconds() / 3600; b = a + 24
    if a < 0: return None
    lo, hi = int(a // 3) * 3, int(-(-b // 3)) * 3
    if hi > (90 if run.hour in (6, 18) else 144): return None
    return list(range(lo, hi + 1, 3))


def latest_run(s_utc, now):
    run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 6)
    for _ in range(12):   # back up to three days
        st = steps_for(run, s_utc)
        if st:
            try: r = requests.get(url(run, st[-1], 'sfc') + '.index', timeout=60)
            except requests.RequestException: time.sleep(10); continue
            if r.ok and r.text.strip(): return run, st
            log('not yet published:', f'{run:%Y-%m-%d %H}z')
        run -= dt.timedelta(hours=6)
    raise SystemExit('no ECMWF IFS 0.1° run covers the next 24 hours')


def fields(run, step, want):
    """the wanted parameters of one step, by byte ranges from the .index (only what we need is downloaded)"""
    import eccodes
    for k in range(5):   # the server sometimes drops a connection: try again
        try: txt = requests.get(url(run, step, 'sfc') + '.index', timeout=60).text; break
        except requests.RequestException: time.sleep(5 * (k + 1))
    else: raise RuntimeError(f'index unavailable: step {step}')
    idx = [json.loads(l) for l in txt.splitlines() if l.strip()]
    have = {e['param']: e for e in idx if e.get('levtype') == 'sfc'}
    out = {}
    for p in want:
        e = have.get(p)
        if not e: continue
        for k in range(5):
            try:
                r = requests.get(url(run, step, 'sfc') + '.grib2', headers={'Range': f"bytes={e['_offset']}-{e['_offset'] + e['_length'] - 1}"}, timeout=180)
                if r.status_code in (200, 206): break
            except requests.RequestException: pass
            time.sleep(5 * (k + 1))
        r.raise_for_status()
        g = eccodes.codes_new_from_message(r.content)
        try:
            ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
            la1, lo1 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees')
            la2 = eccodes.codes_get(g, 'latitudeOfLastGridPointInDegrees'); dlo = eccodes.codes_get(g, 'iDirectionIncrementInDegrees')
            v = eccodes.codes_get_values(g).reshape(nj, ni)
        finally: eccodes.codes_release(g)
        lats = np.linspace(la1, la2, nj); lons = (lo1 + dlo * np.arange(ni)) % 360
        ii = np.array([np.argmin(np.abs(lats - y)) for y in LAT]); jj = np.array([np.argmin(np.abs(lons - x % 360)) for x in LON])
        out[p] = v[np.ix_(ii, jj)].astype(np.float32)
    return out, sorted(have)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--start', help='local Tashkent time, e.g. 2026-12-23T08:00 (default: the next full hour)')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.utcnow()
    s_loc = dt.datetime.fromisoformat(a.start) if a.start else (now + dt.timedelta(hours=TZ + 1)).replace(minute=0, second=0, microsecond=0)
    s_utc = s_loc - dt.timedelta(hours=TZ)
    run, st = latest_run(s_utc, now); log('run', f'{run:%Y-%m-%d %H}z', 'steps', st)
    F = {}; params = None
    from concurrent.futures import ThreadPoolExecutor   # the steps in parallel (the server is slow one by one)
    for step, (f, params) in zip(st, ThreadPoolExecutor(6).map(lambda x: fields(run, x, ['vis', '2t', '2d', '10u', '10v', 'lcc']), st)):
        F[step] = f; log('step', step, sorted(f))
    log('parameters in the 0.1° sfc files:', params)
    try: Zf = fields(run, 0, ['z'])[0].get('z'); Zf = Zf / 9.80665 if Zf is not None else None   # the model's terrain (m): fog above 2000 m is cloud on the slopes
    except Exception as e: Zf = None; log('no terrain:', e)
    direct = all('vis' in F[s] for s in st)
    # hourly: 25 values from s_utc
    H = [(s_utc - run).total_seconds() / 3600 + h for h in range(25)]
    def at(p, h):
        k = max(i for i, s in enumerate(st) if s <= h) if h < st[-1] else len(st) - 2; s0, s1 = st[k], st[k + 1]; w = (h - s0) / (s1 - s0)
        return F[s0][p] * (1 - w) + F[s1][p] * w
    V, RHs, WS = [], [], []
    for h in H:
        if direct: v = np.clip(at('vis', h), 10, 20000)
        else:
            T, Td = at('2t', h) - 273.15, at('2d', h) - 273.15; Td = np.minimum(Td, T)
            es = lambda x: 6.112 * np.exp(17.62 * x / (243.12 + x)); RH = np.clip(100 * es(Td) / es(T), 1, 100)
            w = np.hypot(at('10u', h), at('10v', h))
            v = 1609.34 * 6000 * (T - Td) / RH ** 1.75
            v = v * np.where(w > 3, 1 + (w - 3), 1)
            if all('lcc' in F[s] for s in st):   # low cloud down to the ground with near-saturated, calm air: at least a moderate fog risk (stratus/fog)
                lc = at('lcc', h); v = np.where((RH >= 95) & (w <= 2) & (lc >= 0.8), np.minimum(v, 900), v)
            v = np.clip(v, 30, 20000); RHs.append(RH); WS.append(w)
        V.append(v.astype(np.float32))
    V = np.array(V)
    np.savez_compressed(out / 'fog_fields.npz', V=V, RH=np.array(RHs) if RHs else np.zeros(1), W=np.array(WS) if WS else np.zeros(1), Z=Zf if Zf is not None else np.zeros(1))
    meta = dict(run=f'{run:%Y-%m-%dT%H}:00Z', run_local=f'{run + dt.timedelta(hours=TZ):%Y-%m-%dT%H:%M}', start=f'{s_loc:%Y-%m-%dT%H:%M}', steps=st,
                method='model visibility' if direct else 'estimate: FSL relation from 2 m T, Td and 10 m wind; + low cloud ≥ 0.8 with RH ≥ 95 % and wind ≤ 2 m/s → moderate risk', direct=direct, params=params,
                made=f'{now:%Y-%m-%dT%H:%M}Z', fog_cells_min=int((V < 1000).sum(axis=(1, 2)).min()), fog_cells_max=int((V < 1000).sum(axis=(1, 2)).max()))
    json.dump(meta, open(out / 'fog_meta.json', 'w'), ensure_ascii=False, indent=1); log(meta)


if __name__ == '__main__':
    main()
