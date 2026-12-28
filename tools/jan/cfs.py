"""A third model for the January check: NOAA CFSv2 (the 4 members of the latest 00 UTC cycle that has them; AWS Open Data, public domain).
Only the 14 centres are kept: the daily (Asia/Tashkent) mean 2 m temperature and precipitation per member.
  python3 tools/jan/cfs.py OUTDIR → OUTDIR/cfs.json"""
import datetime as dt, json, pathlib, sys, tempfile, time
import numpy as np, requests
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from fetch import CENTRES

OUT = pathlib.Path(sys.argv[1]); B = 'https://noaa-cfs-pds.s3.amazonaws.com'; S = requests.Session()


def get(u):
    for k in range(3):
        try:
            r = S.get(u, timeout=600)
            if r.status_code == 200: return r.content
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(3)
    return None


def series(blob, var):
    import eccodes
    out = {}; idx = None
    with tempfile.NamedTemporaryFile(suffix='.grb2') as f:
        f.write(blob); f.flush()
        with open(f.name, 'rb') as fh:
            while True:
                g = eccodes.codes_grib_new_from_file(fh)
                if g is None: break
                try:
                    if idx is None: idx = [eccodes.codes_grib_find_nearest(g, la, lo)[0]['index'] for _, lo, la in CENTRES]
                    vd, vt = eccodes.codes_get(g, 'validityDate'), eccodes.codes_get(g, 'validityTime'); v = eccodes.codes_get_values(g)
                    t = dt.datetime.strptime(f"{vd}{vt:04d}", '%Y%m%d%H%M'); out[t] = [float(v[i]) for i in idx]
                finally: eccodes.codes_release(g)
    return out


today = dt.date.today(); res = dict(members=[], run=None)
for back in range(0, 4):
    day = today - dt.timedelta(days=back); run = f"{day:%Y%m%d}00"; got = []
    for m in ('01', '02', '03', '04'):
        T = get(f"{B}/cfs.{day:%Y%m%d}/00/time_grib_{m}/tmp2m.{m}.{run}.daily.grb2"); Pr = get(f"{B}/cfs.{day:%Y%m%d}/00/time_grib_{m}/prate.{m}.{run}.daily.grb2")
        print('CFS', run, m, 'tmp2m', None if T is None else len(T) // 1_000_000, 'MB · prate', None if Pr is None else len(Pr) // 1_000_000, 'MB', flush=True)
        if T is None or Pr is None: continue
        ts, ps = series(T, 'tmp2m'), series(Pr, 'prate'); D = {}
        for t, v in ts.items():
            d_ = (t + dt.timedelta(hours=5) - dt.timedelta(hours=1)).date()
            if d_.year == 2027 and d_.month == 1: D.setdefault(str(d_), dict(t=[], p=[]))['t'].append([x - 273.15 for x in v])
        for t, v in ps.items():   # the 6-hour mean rate (kg m⁻² s⁻¹) ending at the time → mm in 6 h
            d_ = (t + dt.timedelta(hours=5) - dt.timedelta(hours=1)).date()
            if d_.year == 2027 and d_.month == 1: D.setdefault(str(d_), dict(t=[], p=[]))['p'].append([x * 6 * 3600 for x in v])
        got.append({k: dict(t=np.mean(v['t'], 0).round(2).tolist() if v['t'] else None, mm=np.sum(v['p'], 0).round(2).tolist() if v['p'] else None, n=len(v['t'])) for k, v in sorted(D.items())})
    if got: res = dict(run=run, members=got, names=[c[0] for c in CENTRES]); break
json.dump(res, open(OUT / 'cfs.json', 'w')); print('CFS run', res['run'], 'members', len(res['members']), 'days', len(res['members'][0]) if res['members'] else 0)
