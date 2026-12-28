"""OSMON · Yanvar prognozi — the data (all open, public domain):
  · NOAA GEFS 35-day run, the ensemble mean (geavg, 0.5°, AWS Open Data): 2 m temperature, 6-h precipitation, MSLP, 500 hPa height,
    850 / 700 hPa wind, 700 hPa temperature and humidity — every 6 h to 840 h
  · the 1991–2020 normals from NOAA PSL: CPC Global Unified daily Tmax / Tmin / precipitation (0.5°), NCEP/NCAR Reanalysis daily SLP and
    500 hPa height (2.5°)
  python3 tools/jan/fetch.py OUTDIR  → gefs.npz, normals.npz, meta.json"""
import datetime as dt, json, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests

OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session(); S.headers.update({'User-Agent': 'OsmonObHavo/1.0'})
G = 'https://noaa-gefs-pds.s3.amazonaws.com'
WANT = {'t2': ('TMP', '2 m above ground'), 'msl': ('PRMSL', 'mean sea level'), 'z500': ('HGT', '500 mb'), 'u850': ('UGRD', '850 mb'), 'v850': ('VGRD', '850 mb'),
        'u700': ('UGRD', '700 mb'), 'v700': ('VGRD', '700 mb'), 't700': ('TMP', '700 mb'), 'r700': ('RH', '700 mb'), 't850': ('TMP', '850 mb')}
LATN, LATS, LONW, LONE = 75.0, 5.0, 0.0, 140.0   # the crop (0.5°)


def get(url, rng=None, tries=4):
    for k in range(tries):
        try:
            r = S.get(url, headers={'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else None, timeout=120)
            if r.status_code in (200, 206): return r
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(2 * (k + 1))
    return None


def decode(b):
    import eccodes
    m = eccodes.codes_new_from_message(b)
    try:
        ni, nj = eccodes.codes_get(m, 'Ni'), eccodes.codes_get(m, 'Nj'); v = eccodes.codes_get_values(m).reshape(nj, ni).astype(np.float32)
        la1 = eccodes.codes_get(m, 'latitudeOfFirstGridPointInDegrees')
    finally: eccodes.codes_release(m)
    if la1 < 0: v = v[::-1]
    d = 180 / (nj - 1); r0, r1 = int(round((90 - LATN) / d)), int(round((90 - LATS) / d)) + 1; c0, c1 = int(round(LONW / d)), int(round(LONE / d)) + 1
    return v[r0:r1, c0:c1]


def gefs():
    today = dt.datetime.now(dt.timezone.utc).date(); run = None
    for k in range(3):
        d = today - dt.timedelta(days=k)
        if get(f"{G}/gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f840.idx", tries=2) is not None: run = dt.datetime(d.year, d.month, d.day); break
    if run is None: sys.exit('no GEFS 35-day run found')
    url = lambda f: f"{G}/gefs.{run:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f{f:03d}"
    files = list(range(3, 241, 3)) + list(range(246, 841, 6))
    def idx(f):
        r = get(url(f) + '.idx'); E = {}
        if r is None: return f, E
        L = r.text.strip().split('\n')
        for i, l in enumerate(L):
            p = l.split(':')
            if len(p) < 6: continue
            end = int(L[i + 1].split(':')[1]) - 1 if i + 1 < len(L) else ''
            if p[3] == 'APCP' and p[4] == 'surface':
                a, b = [int(x) for x in p[5].split(' ')[0].split('-')]; E['tp'] = ((int(p[1]), end), (a, b))
            if f % 6 == 0:
                for k, (var, lev) in WANT.items():
                    if p[3] == var and p[4] == lev and k not in E: E[k] = ((int(p[1]), end), None)
        return f, E
    with ThreadPoolExecutor(16) as ex: IDX = dict(ex.map(idx, files))
    print('GEFS run', run, 'files with index', sum(1 for v in IDX.values() if v), '/', len(files), flush=True)
    jobs = [(f, k, rg, acc) for f, E in IDX.items() for k, (rg, acc) in E.items()]
    R = {}
    def one(j):
        f, k, rg, acc = j; r = get(url(f), rg); return f, k, acc, (decode(r.content) if r is not None else None)
    with ThreadPoolExecutor(24) as ex:
        for f, k, acc, v in ex.map(one, jobs):
            if v is not None: R[(f, k)] = (v, acc)
    steps = list(range(6, 841, 6)); shape = next(iter(R.values()))[0].shape; A = {}
    for k in WANT:
        a = np.full((len(steps), *shape), np.nan, np.float32)
        for i, s in enumerate(steps):
            if (s, k) in R: a[i] = R[(s, k)][0]
        if k.startswith('t'): a -= 273.15
        if k == 'msl': a /= 100.0
        if k == 'z500': a /= 10.0
        A[k] = a
    # precipitation: each 6-h interval (s−6, s] from the accumulations the files carry (0–6 / 6–12 … or 3-h pieces before 240 h)
    tp = np.full((len(steps), *shape), np.nan, np.float32); pieces = {}
    for (f, k), (v, acc) in R.items():
        if k == 'tp': pieces[acc] = v
    for i, s in enumerate(steps):
        if (s - 6, s) in pieces: tp[i] = pieces[(s - 6, s)]
        elif (s - 6, s - 3) in pieces and (s - 3, s) in pieces: tp[i] = pieces[(s - 6, s - 3)] + pieces[(s - 3, s)]
        elif (s - 3, s) in pieces and (s - 6 - (s - 6) % 6, s - 3) in pieces: tp[i] = pieces[(s - 3, s)]   # never happens with the GFS pattern; kept explicit
    A['tp'] = tp
    miss = {k: int(np.isnan(v).all(axis=(1, 2)).sum()) for k, v in A.items()}
    print('missing steps per variable', miss, '· precipitation pieces', sorted(pieces)[:6], '…', flush=True)
    np.savez_compressed(OUT / 'gefs.npz', run=run.isoformat(), steps=np.array(steps), lat=np.arange(LATN, LATS - 0.01, -0.5), lon=np.arange(LONW, LONE + 0.01, 0.5),
                        **{k: v.astype(np.float16) for k, v in A.items()})
    return run, miss


def nc(urls):
    for u in urls:
        r = get(u, tries=2)
        if r is not None and len(r.content) > 10000:
            p = OUT / u.split('/')[-1]; p.write_bytes(r.content); print('normal', u, len(r.content) // 1_000_000, 'MB', flush=True); return p, u
    print('NOT FOUND', urls, flush=True); return None, None


def normals():
    import netCDF4
    P = 'https://downloads.psl.noaa.gov/Datasets'; N = {}; src = {}
    def crop(p, var, lev=None):
        D = netCDF4.Dataset(p); la = D['lat'][:].astype(float); lo = D['lon'][:].astype(float); v = D[var]
        n = 31 if v.shape[0] >= 365 else 1   # a daily long-term mean (365 days from 1 January) or a monthly one (January first)
        a = v[:n, list(D['level'][:]).index(lev)] if lev is not None else v[:n]
        a = np.ma.filled(a.astype(np.float32), np.nan); D.close()
        if la[0] < la[-1]: la = la[::-1]; a = a[:, ::-1]
        r = (la <= LATN + 1e-6) & (la >= LATS - 1e-6); c = (lo >= LONW - 1e-6) & (lo <= LONE + 1e-6)
        return a[:, r][:, :, c], la[r], lo[c]
    for k, var, sub, lev in (('tmax', 'tmax', 'cpc_global_temp/tmax.day.ltm.1991-2020.nc', None), ('tmin', 'tmin', 'cpc_global_temp/tmin.day.ltm.1991-2020.nc', None),
                             ('pr', 'precip', 'cpc_global_precip/precip.day.ltm.1991-2020.nc', None)):
        p, u = nc([f'{P}/{sub}'])
        if p: N[k], N[k + '_lat'], N[k + '_lon'] = crop(p, var); src[k] = u; p.unlink()
    for k, var, sub, lev in (('slp', 'slp', 'surface/slp.day.ltm.1991-2020.nc', None), ('z500', 'hgt', 'pressure/hgt.day.ltm.1991-2020.nc', 500)):
        m = sub.replace('.day.', '.mon.')
        p, u = nc([f'{P}/ncep.reanalysis/Dailies/{sub}', f'{P}/ncep.reanalysis.dailies/{sub}', f'{P}/ncep.reanalysis.derived/{m}', f'{P}/ncep.reanalysis/Monthlies/{m}',
                   f'{P}/ncep.reanalysis.derived/{m.replace("1991-2020", "1981-2010")}', f'{P}/ncep.reanalysis/Monthlies/{m.replace("1991-2020", "1981-2010")}'])
        if p: a, la, lo = crop(p, var, lev); N[k] = a / (10.0 if k == 'z500' else 1.0); N[k + '_lat'], N[k + '_lon'] = la, lo; src[k] = u; p.unlink()
    np.savez_compressed(OUT / 'normals.npz', **N); return src


if __name__ == '__main__':
    run, miss = gefs(); src = normals()
    json.dump(dict(gefs_run=run.isoformat(), missing=miss, normals=src), open(OUT / 'meta.json', 'w'), indent=1); print(json.dumps(src, indent=1))
