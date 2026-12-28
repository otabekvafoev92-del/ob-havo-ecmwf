"""OSMON · El Niño va La Niña — the data (NOAA, public domain):
  · NOAA OISST v2.1 daily SST anomaly (0.25°): the latest available day, and a La Niña example (15.12.2010)
  · NOAA CPC indices: the relative ONI (RONI) or ONI (3-month Niño-3.4), and the weekly Niño-3.4 (1991–2020 base)
  python3 tools/enso/fetch.py OUTDIR → sst_now.npz, sst_nina.npz, oni.json, weekly.json, meta.json"""
import datetime as dt, json, pathlib, sys, time
import numpy as np, requests
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); S = requests.Session(); S.headers.update({'User-Agent': 'OsmonObHavo/1.0'}); meta = {}
def get(u, tries=3):
    for k in range(tries):
        try:
            r = S.get(u, timeout=120)
            if r.status_code == 200: return r
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(2 * (k + 1))
    return None
def oisst(day, name):
    import netCDF4
    base = 'https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr'
    for suf in ('', '_preliminary'):
        u = f"{base}/{day:%Y%m}/oisst-avhrr-v02r01.{day:%Y%m%d}{suf}.nc"; r = get(u, 2)
        if r is None: continue
        p = OUT / 'x.nc'; p.write_bytes(r.content); D = netCDF4.Dataset(p)
        a = np.ma.filled(D['anom'][0, 0].astype(np.float32), np.nan); s = np.ma.filled(D['sst'][0, 0].astype(np.float32), np.nan); D.close(); p.unlink()
        a = a[::-1]; s = s[::-1]   # rows from 90°N
        a4 = np.nanmean(a.reshape(360, 2, 720, 2), axis=(1, 3)); s4 = np.nanmean(s.reshape(360, 2, 720, 2), axis=(1, 3))   # → 0.5°
        np.savez_compressed(OUT / name, anom=a4.astype(np.float16), sst=s4.astype(np.float16), day=str(day)); meta[name] = u; print(name, u, flush=True); return True
    return False
today = dt.date.today()
for k in range(1, 20):
    if oisst(today - dt.timedelta(days=k), 'sst_now.npz'): break
oisst(dt.date(2010, 12, 15), 'sst_nina.npz')
for name, urls in (('oni.json', ['https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt', 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt']),
                   ('weekly.json', ['https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for'])):
    for u in urls:
        r = get(u)
        if r is None or len(r.text) < 500: continue
        rows = []
        if name == 'oni.json':
            for l in r.text.splitlines()[1:]:
                p = l.split()
                if len(p) >= 4:
                    try: rows.append(dict(season=p[0], year=int(p[1]), total=float(p[2]) if len(p) > 4 else None, anom=float(p[-1])))
                    except ValueError: pass
        else:
            for l in r.text.splitlines():
                p = l.split()
                if len(p) >= 9 and p[0][:2].isdigit() and len(p[0]) == 9:
                    try: rows.append(dict(week=p[0], nino12=float(p[2]), nino3=float(p[4]), nino34=float(p[6]), nino4=float(p[8])))
                    except ValueError: pass
        json.dump(rows, open(OUT / name, 'w')); meta[name] = u; print(name, u, len(rows), rows[-2:] if rows else None, flush=True); break
json.dump(meta, open(OUT / 'meta.json', 'w'), indent=1)
