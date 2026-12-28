"""OSMON · Atmosfera tahlili / 7 kunlik sinoptik prognoz — the Multi-Model Engine (open data only; test branch synoptic-demo).

  python3 tools/synoptic/fetch.py OUTDIR
  → OUTDIR/<model>.npz  global fields at 0.5° (rows N→S from 90°N, cols 0…359.5°E), every 6 h to 168 h, float16, units SI-friendly
                        (msl hPa, t2/t850 °C, z500 dam, u/v m/s, tp mm accumulated), + the 14 centres' 6-hourly series
    OUTDIR/models.json  what came: model, run (UTC), grid, steps, fields, source URL — a model that did not come is listed with the reason
Models: ECMWF IFS (open data, 0.25° → 0.5°), ECMWF AIFS Single (open data), NOAA GFS (AWS open data, 0.25° → 0.5°; also 10 hPa wind).
Each GRIB message is read by its byte range from the official index (.index JSON / .idx); nothing is interpolated in time or invented."""
import datetime as dt, json, pathlib, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests

UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}
STEPS = list(range(0, 181, 6))   # to 180 h: the 7th local day is complete (00 and 12 UTC runs)
CENTRES = [('Toshkent', 69.24, 41.30), ('Nukus', 59.61, 42.46), ('Urganch', 60.63, 41.55), ('Buxoro', 64.42, 39.77), ('Navoiy', 65.38, 40.10),
           ('Qarshi', 65.79, 38.86), ('Termiz', 67.28, 37.22), ('Samarqand', 66.96, 39.65), ('Jizzax', 67.84, 40.12), ('Guliston', 68.78, 40.49),
           ('Nurafshon', 69.36, 41.04), ('Namangan', 71.67, 41.00), ('Andijon', 72.34, 40.78), ('Farg‘ona', 71.78, 40.39)]
ECM = ['https://data.ecmwf.int/forecasts', 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com']
# what we read from each model: name → (ECMWF param, levtype, level) / (GFS var, level)
EC_WANT = {'msl': ('msl', 'sfc', None), 't2': ('2t', 'sfc', None), 'tp': ('tp', 'sfc', None), 'u10': ('10u', 'sfc', None), 'v10': ('10v', 'sfc', None),
           'z500': ('gh', 'pl', 500), 't850': ('t', 'pl', 850), 'u850': ('u', 'pl', 850), 'v850': ('v', 'pl', 850), 'u250': ('u', 'pl', 250), 'v250': ('v', 'pl', 250),
           'r700': ('r', 'pl', 700), 'sf': ('sf', 'sfc', None), 'tcc': ('tcc', 'sfc', None)}
GFS_WANT = {'msl': ('PRMSL', 'mean sea level'), 't2': ('TMP', '2 m above ground'), 'z500': ('HGT', '500 mb'), 't850': ('TMP', '850 mb'),
            'u250': ('UGRD', '250 mb'), 'v250': ('VGRD', '250 mb'), 'u10hpa': ('UGRD', '10 mb'), 'u850': ('UGRD', '850 mb'), 'v850': ('VGRD', '850 mb')}
S = requests.Session(); S.headers.update(UA)


def get(url, rng=None, tries=4):
    for k in range(tries):
        try:
            r = S.get(url, headers={'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else None, timeout=120)
            if r.status_code in (200, 206): return r
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(3 * (k + 1))
    return None


def decode(msg):
    import eccodes
    g = eccodes.codes_new_from_message(msg)
    try:
        ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj'); la1 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'); lo1 = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees')
        v = eccodes.codes_get_values(g).reshape(nj, ni).astype(np.float32)
    finally: eccodes.codes_release(g)
    if la1 < 0: v = v[::-1]                                   # rows from the north
    if lo1 > 179: v = np.roll(v, -int(round((360 - lo1) / (360 / ni))) % ni, axis=1)   # ECMWF open data starts at 180°W → shift to 0°E
    elif lo1 < 0: v = np.roll(v, int(round(lo1 / (360 / ni))), axis=1)
    return v


def to05(v):   # 0.25° → 0.5° by taking every second point (the model's own values, no smoothing pretending to be more)
    return v[::2, ::2] if v.shape[1] == 1440 else v


def pts(v):
    nj, ni = v.shape; d = 180 / (nj - 1)
    return [float(v[int(round((90 - la) / d)), int(round((lo % 360) / (360 / ni))) % ni]) for _, lo, la in CENTRES]


def ecmwf(model, path, run, only=None):
    """IFS: ifs/0p25/oper; AIFS: aifs-single/0p25/oper — the index of each step, then every wanted field by its byte range"""
    base = None
    def iurl(b, s): return f"{b}/{run:%Y%m%d}/{run:%H}z/{path}/{run:%Y%m%d%H}0000-{s}h-oper-fc"
    for b in ECM:
        if get(iurl(b, 180) + '.index', tries=2) is not None: base = b; break
    if base is None: return None, 'no index at 180 h'
    idx = {}
    def one_idx(s):
        r = get(iurl(base, s) + '.index'); E = {}
        if r is None: return s, E
        for l in r.text.splitlines():
            try: e = json.loads(l)
            except Exception: continue
            for k, (p, lt, lv) in EC_WANT.items():
                if only and k not in only: continue
                if e.get('param') == p and e.get('levtype') == lt and (lv is None or str(e.get('levelist')) == str(lv)): E[k] = (e['_offset'], e['_offset'] + e['_length'] - 1)
        return s, E
    with ThreadPoolExecutor(16) as ex: idx = dict(ex.map(one_idx, STEPS))
    jobs = [(s, k, rg) for s, E in idx.items() for k, rg in E.items()]
    F = {}
    def one(j):
        s, k, rg = j; r = get(iurl(base, s) + '.grib2', rg); return s, k, (decode(r.content) if r is not None else None)
    with ThreadPoolExecutor(24) as ex:
        for s, k, v in ex.map(one, jobs):
            if v is None: continue
            F.setdefault(k, {})[s] = v
    return pack(model, run, F, iurl(base, 0) + '.grib2', 'ECMWF open data (CC BY 4.0)'), None


def gfs(run):
    def u(s): return f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{s:03d}"
    if get(u(180) + '.idx', tries=2) is None: return None, 'no index at 180 h'
    def one_idx(s):
        r = get(u(s) + '.idx'); E = {}
        if r is None: return s, E
        L = r.text.strip().splitlines()
        for i, l in enumerate(L):
            p = l.split(':')
            if len(p) < 6: continue
            for k, (var, lev) in GFS_WANT.items():
                if p[3] == var and p[4] == lev and k not in E:
                    end = int(L[i + 1].split(':')[1]) - 1 if i + 1 < len(L) else ''
                    E[k] = (int(p[1]), end)
        return s, E
    with ThreadPoolExecutor(16) as ex: idx = dict(ex.map(one_idx, STEPS))
    F = {}
    def one(j):
        s, k, rg = j; r = get(u(s), rg); return s, k, (decode(r.content) if r is not None else None)
    with ThreadPoolExecutor(24) as ex:
        for s, k, v in ex.map(one, [(s, k, rg) for s, E in idx.items() for k, rg in E.items()]):
            if v is not None: F.setdefault(k, {})[s] = v
    return pack('GFS', run, F, u(0), 'NOAA GFS (public domain, AWS Open Data)'), None


def pack(model, run, F, src, lic):
    out = {}; P = {}
    for k, D in F.items():
        a = np.full((len(STEPS), 361, 720), np.nan, np.float32)
        for i, s in enumerate(STEPS):
            if s in D:
                v = D[s]
                if k in ('t2', 't850') and np.nanmean(v) > 150: v = v - 273.15
                if k == 'msl': v = v / 100.0
                if k == 'z500' and np.nanmean(v) > 2000: v = v / 10.0        # gh m → dam
                if k in ('tp', 'sf') and model != 'GFS': v = v * 1000.0
                if k == 'tcc' and np.nanmax(v) <= 1.01: v = v * 100.0
                a[i] = to05(v); P.setdefault(k, [None] * len(STEPS))[i] = pts(v)
        out[k] = a.astype(np.float16)
    return dict(model=model, run=run, arrays=out, points=P, src=src, lic=lic)


def latest(check, hours=(0, 12)):
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    r = now - dt.timedelta(hours=now.hour % 12)
    for k in range(6):
        run = r - dt.timedelta(hours=12 * k)
        if run.hour in hours and check(run): return run
    return None


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); M = []; t0 = time.time()
    def ec_ok(path): return lambda run: any(get(f"{b}/{run:%Y%m%d}/{run:%H}z/{path}/{run:%Y%m%d%H}0000-180h-oper-fc.index", tries=1) is not None for b in ECM)
    jobs = []
    for model, path in (('IFS', 'ifs/0p25/oper'), ('AIFS', 'aifs-single/0p25/oper')):
        run = latest(ec_ok(path)); jobs.append((model, path, run))
    gr = latest(lambda run: get(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f180.idx", tries=1) is not None, (0, 6, 12, 18))
    def run_job(j):
        t = time.time(); name = j[0]
        try:
            if name == 'GFS': R, why = gfs(j[1]) if j[1] else (None, 'no complete run')
            else: R, why = ecmwf(name, j[1], j[2]) if j[2] else (None, 'no complete run')
        except Exception as e: R, why = None, f'{type(e).__name__}: {e}'
        return name, R, why, time.time() - t
    with ThreadPoolExecutor(3) as ex:
        for name, R, why, secs in ex.map(run_job, jobs + [('GFS', gr)]):
            if R is None: M.append(dict(model=name, ok=False, why=why)); print(name, 'NOT used:', why, flush=True); continue
            np.savez_compressed(out / f'{name}.npz', run=f"{R['run']:%Y-%m-%dT%H:%MZ}", steps=np.array(STEPS), **R['arrays'])
            M.append(dict(model=name, ok=True, run=f"{R['run']:%Y-%m-%dT%H:%MZ}", grid='0.5° (from 0.25°)', steps=STEPS, fields=sorted(R['arrays']), src=R['src'], license=R['lic'],
                          points={k: v for k, v in R['points'].items()}, secs=round(secs)))
            print(name, R['run'], 'fields', sorted(R['arrays']), f'{secs:.0f} s', flush=True)
    # the run of one day before (the same hour): the centres' temperature and precipitation, to say what changed since yesterday
    ifs = next((m for m in M if m['model'] == 'IFS' and m['ok']), None)
    if ifs:
        prev = dt.datetime.fromisoformat(ifs['run'].replace('Z', '')) - dt.timedelta(hours=24)
        try:
            R, why = ecmwf('IFS_prev', 'ifs/0p25/oper', prev, only={'t2', 'tp'})
            if R: M.append(dict(model='IFS_prev', ok=True, run=f"{prev:%Y-%m-%dT%H:%MZ}", points=R['points'], fields=['t2', 'tp'], src=R['src'])); print('IFS one day before', prev, flush=True)
            else: M.append(dict(model='IFS_prev', ok=False, why=why))
        except Exception as e: M.append(dict(model='IFS_prev', ok=False, why=str(e)[:120]))
    json.dump(dict(made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}', centres=CENTRES, models=M, secs=round(time.time() - t0)), open(out / 'models.json', 'w'), ensure_ascii=False)
    print('all', round(time.time() - t0), 's')


if __name__ == '__main__':
    main()
