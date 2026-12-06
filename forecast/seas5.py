"""January 2027 by decades from ECMWF SEAS5 (C3S, CDS «seasonal-original-single-levels», system 51).

  python -m forecast.seas5 out_dir [--year 2027 --month 1 --init 2026-12-01] [--cache forecast_cache]

What it does
  1. Downloads the real-time forecast (all members) and the hindcasts 1993–2016 (same start date, same leads):
     2 m temperature every 6 h and total precipitation (accumulated since the start) at 00 UTC of every day of the target month and the day after.
  2. Per member: the area-weighted mean over the country and each region (cell share × cos latitude, the borders of the Osmon reanalysis),
     then per decade (1–10, 11–20, 21–end): mean temperature, precipitation total (difference of the accumulations at the decade's ends).
  3. Bias: the anomaly of each forecast member against the hindcast mean of the SAME decade and lead (temperature: difference; precipitation: ratio),
     put on the ERA5-Land 1991–2020 normal of that decade (so the °C and mm are on the reanalysis' scale).
  4. Probabilities: the share of forecast members below / between / above the terciles of the hindcast distribution (all years × members) of the same decade.
  5. Writes fc.json (all numbers), table.csv (the calculation table) and a log of the checks (coverage, units, probabilities summing to 100 %).
Nothing is invented: a decade the data do not cover is marked unavailable."""
import os, sys, json, csv, argparse, pathlib, datetime as dt, calendar
import numpy as np
from reanalysis.config import settings as S
from reanalysis.boundaries import uz
from reanalysis.aggregation.area import weights, wmean, to_pm180

AREA = [46.5, 55.0, 36.5, 74.0]
HC_YEARS = list(range(1993, 2017))


def client():
    import cdsapi
    return cdsapi.Client(url=os.environ.get('CDSAPI_URL', 'https://cds.climate.copernicus.eu/api'), key=os.environ['CDSAPI_KEY'], quiet=True, retry_max=500, sleep_max=60, timeout=600)


def leads(init, year, month):
    """6-hourly leads (h) of the target month + its next day 00 UTC; the 00 UTC leads of every day boundary (for the accumulated precipitation)."""
    d0 = dt.datetime(year, month, 1); n = calendar.monthrange(year, month)[1]; h0 = int((d0 - init).total_seconds() // 3600)
    t6 = list(range(h0, h0 + n * 24 + 1, 6)); d24 = list(range(h0, h0 + n * 24 + 1, 24)); return t6, d24, n


def fetch(kind, years, init, lt, var, path):
    if path.exists() and path.stat().st_size > 1000: return path
    req = dict(originating_centre='ecmwf', system='51', variable=[var], year=[str(y) for y in years], month=[f'{init.month:02d}'], day=[f'{init.day:02d}'],
               leadtime_hour=[str(h) for h in lt], area=AREA, data_format='grib')
    print('request', kind, var, len(years), 'years', len(lt), 'leads', flush=True); client().retrieve('seasonal-original-single-levels', req, str(path)); return path


def open_grib(path, short):
    import xarray as xr
    ds = xr.open_dataset(path, engine='cfgrib', backend_kwargs={'filter_by_keys': {'shortName': short}, 'indexpath': ''})
    v = ds[list(ds.data_vars)[0]]
    if 'number' not in v.dims: v = v.expand_dims('number')
    if 'time' not in v.dims: v = v.expand_dims('time')
    return v.transpose('time', 'number', 'step', 'latitude', 'longitude'), ds


def synth(init, t6, d24):
    """Test data only (marked synthetic): smooth fields with a warm signal and a member spread."""
    import xarray as xr
    rng = np.random.default_rng(7); la = np.arange(46.0, 36.9, -1.0); lo = np.arange(55.0, 74.1, 1.0)
    def mk(nt, nm, steps, base, kind):
        st = np.array(steps, 'timedelta64[h]'); a = np.zeros((nt, nm, len(steps), len(la), len(lo)))
        for i in range(nt):
            for m in range(nm):
                off = rng.normal(0, 1.5) + (1.2 if kind == 'fc' else 0)
                for k, h in enumerate(steps):
                    if base == 't': a[i, m, k] = 273.15 + 2 - (la[:, None] - 41) * 0.9 + off + 3 * np.sin(h / 24 * 2 * np.pi) * 0
                    else: a[i, m, k] = (h / 24) * 0.0012 * (1 + 0.3 * rng.normal()) * (1.15 if kind == 'fc' else 1) * np.clip((44 - la[:, None]) / 6, 0.2, 1.5) * np.ones(len(lo))
        if base == 'p': a = np.maximum.accumulate(a, axis=2)
        tm = np.array([np.datetime64(init.replace(year=y), 'ns') for y in ([init.year] if kind == 'fc' else HC_YEARS)])
        return xr.DataArray(a, dims=('time', 'number', 'step', 'latitude', 'longitude'), coords=dict(time=tm, number=np.arange(nm), step=st, latitude=la, longitude=lo), attrs={'units': 'K' if base == 't' else 'm'})
    return mk(1, 51, t6, 't', 'fc'), mk(1, 51, d24, 'p', 'fc'), mk(len(HC_YEARS), 25, t6, 't', 'hc'), mk(len(HC_YEARS), 25, d24, 'p', 'hc')


def decades(n): return [(1, 10), (11, 20), (21, n)]


def territory_series(v, W):
    """(time, number, step) area means."""
    return wmean(v.values, W)


def compute(args):
    out = pathlib.Path(args.out); out.mkdir(parents=True, exist_ok=True); cache = pathlib.Path(args.cache); cache.mkdir(parents=True, exist_ok=True)
    init = dt.datetime.fromisoformat(args.init); t6, d24, n = leads(init, args.year, args.month); log = []
    if args.fixture: FT, FP, HT, HP = synth(init, t6, d24)
    else:
        f_t = fetch('forecast', [init.year], init, t6, '2m_temperature', cache / f'fc_t2m_{init:%Y%m%d}.grib')
        f_p = fetch('forecast', [init.year], init, d24, 'total_precipitation', cache / f'fc_tp_{init:%Y%m%d}.grib')
        h_t = fetch('hindcast', HC_YEARS, init, t6, '2m_temperature', cache / f'hc_t2m_{init:%m%d}.grib')
        h_p = fetch('hindcast', HC_YEARS, init, d24, 'total_precipitation', cache / f'hc_tp_{init:%m%d}.grib')
        FT, _ = open_grib(f_t, '2t'); FP, _ = open_grib(f_p, 'tp'); HT, _ = open_grib(h_t, '2t'); HP, _ = open_grib(h_p, 'tp')
    lats, lons = FT['latitude'].values, to_pm180(FT['longitude'].values)
    regions = uz.load(); terr = [dict(id='UZ', name={'ru': 'Узбекистан', 'uz': 'O‘zbekiston', 'en': 'Uzbekistan'}, geom=uz.country(regions))] + [dict(id=f"R{r['id']}", name=r['name'], geom=r['geom']) for r in regions]
    # checks: coverage, members, units
    vt = (FT['time'].values[0] + FT['step'].values).astype('datetime64[h]')
    need0, need1 = np.datetime64(f'{args.year}-{args.month:02d}-01T00', 'h'), np.datetime64(f'{args.year}-{args.month:02d}-{n:02d}T18', 'h')
    cover = bool(vt.min() <= need0 and vt.max() >= need1); log.append(f'coverage {str(vt.min())}..{str(vt.max())}: {"full" if cover else "INCOMPLETE"}')
    units = {'t2m': FT.attrs.get('units'), 'tp': FP.attrs.get('units')}; log.append(f'units {units}')
    meta = dict(model='ECMWF SEAS5 (system 51)', source='C3S Climate Data Store · seasonal-original-single-levels', init=str(FT['time'].values[0])[:10],
                members=int(FT.sizes['number']), hindcast_years=f'{HC_YEARS[0]}–{HC_YEARS[-1]}', hindcast_members=int(HT.sizes['number']), grid='1°', coverage_full=cover,
                synthetic=bool(args.fixture), updated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), normal='ERA5-Land 1991–2020', year=args.year, month=args.month, days=n)
    if not cover: (out / 'fc.json').write_text(json.dumps(dict(meta=meta, status='incomplete', log=log), ensure_ascii=False, indent=1)); print('\n'.join(log)); return
    # the ERA5-Land normals of the decades (the monthly normals of the month and its neighbours; the daily temperature normal by mean-preserving interpolation)
    from reanalysis.jobs.run_month import load_normals
    os.environ.setdefault(S.CDS_KEY_ENV, os.environ.get('CDSAPI_KEY', ''))
    import xarray as xr
    # weights on the SEAS5 grid and on the ERA5-Land grid (the normals use the latter)
    W = {t['id']: weights(t['geom'], lats, lons) for t in terr}
    import tempfile; work = tempfile.mkdtemp()
    el = np.round(np.arange(S.AREA['south'], S.AREA['north'] + 1e-6, S.GRID), 2)[::-1]; eo = np.round(np.arange(S.AREA['west'], S.AREA['east'] + 1e-6, S.GRID), 2)
    WE = {t['id']: weights(t['geom'], el, eo) for t in terr}
    pm, nx = (args.month - 2) % 12 + 1, args.month % 12 + 1
    NM = {m: load_normals(m, WE, args.ncache, bool(args.fixture), work) for m in (pm, args.month, nx)}
    days_prev = calendar.monthrange(args.year - (1 if args.month == 1 else 0), pm)[1]; days_next = calendar.monthrange(args.year + (1 if args.month == 12 else 0), nx)[1]

    def tnorm_daily(tid):
        a, b, c = NM[args.month][tid]['t'], NM[pm][tid]['t'], NM[nx][tid]['t']; xs = np.arange(n) + 0.5
        cur = np.interp(xs, [-days_prev / 2, n / 2, n + days_next / 2], [b, a, c]); return cur + (a - cur.mean())

    hours = np.array(t6) ; day_of = (hours - hours[0]) // 24 + 1    # day of the target month of each 6-hourly lead (the last lead = day n+1 00 UTC, dropped)
    res = {'meta': meta, 'decades': [], 'territories': [], 'log': log}
    D = decades(n)
    for a, b in D: res['decades'].append(dict(start=f'{args.year}-{args.month:02d}-{a:02d}', end=f'{args.year}-{args.month:02d}-{b:02d}', days=b - a + 1))
    rows = []
    for t in terr:
        W_ = W[t['id']]; ft = territory_series(FT, W_)[0] - 273.15; ht = territory_series(HT, W_) - 273.15       # (number, step) / (year, number, step)
        fp = territory_series(FP, W_)[0] * 1000.0; hp = territory_series(HP, W_) * 1000.0                                   # m → mm, accumulated since the start
        tn = tnorm_daily(t['id']); pn_day = NM[args.month][t['id']]['p'] / n
        out_t = dict(id=t['id'], name=t['name'], decades=[])
        for k, (a, b) in enumerate(D):
            sel = (day_of >= a) & (day_of <= b)
            f_dec = np.nanmean(ft[:, sel], axis=1); h_dec = np.nanmean(ht[:, :, sel], axis=2)                                # per member
            fpd = fp[:, b] - fp[:, a - 1]; hpd = hp[:, :, b] - hp[:, :, a - 1]                                                 # the accumulation over days a..b (index = day boundary)
            fpd = np.clip(fpd, 0, None); hpd = np.clip(hpd, 0, None)
            tnorm = float(np.mean(tn[a - 1:b])); pnorm = pn_day * (b - a + 1)
            t_anom_m = f_dec - np.nanmean(h_dec); t_abs_m = tnorm + t_anom_m
            hm = np.nanmean(hpd); ratio_m = fpd / hm if hm > 0.05 else np.full_like(fpd, np.nan); p_abs_m = pnorm * ratio_m if hm > 0.05 else fpd
            tq = np.nanpercentile(h_dec.ravel(), [100 / 3, 200 / 3]); pq = np.nanpercentile(hpd.ravel(), [100 / 3, 200 / 3])
            pt = [float(np.mean(f_dec < tq[0])), float(np.mean((f_dec >= tq[0]) & (f_dec <= tq[1]))), float(np.mean(f_dec > tq[1]))]
            pp = [float(np.mean(fpd < pq[0])), float(np.mean((fpd >= pq[0]) & (fpd <= pq[1]))), float(np.mean(fpd > pq[1]))]
            q = lambda v, p_: float(np.nanpercentile(v, p_))
            dd = dict(t_med=q(t_abs_m, 50), t_p10=q(t_abs_m, 10), t_p90=q(t_abs_m, 90), t_norm=tnorm, t_anom=q(t_anom_m, 50), t_anom_p10=q(t_anom_m, 10), t_anom_p90=q(t_anom_m, 90),
                      p_med=q(p_abs_m, 50), p_p10=q(p_abs_m, 10), p_p90=q(p_abs_m, 90), p_norm=pnorm, p_pct=(q(p_abs_m, 50) / pnorm * 100) if pnorm > 0.05 else None,
                      prob_t=pt, prob_p=pp)
            for cat, pr in (('t', pt), ('p', pp)):
                if abs(sum(pr) - 1) > 1e-6: log.append(f"{t['id']} d{k + 1} {cat}: probabilities sum {sum(pr):.3f}")
            # a signal only when one category is clearly favoured (≥ 50 % and ahead of the opposite one by ≥ 15 points)
            for cat, pr in (('t', pt), ('p', pp)):
                i = int(np.argmax(pr)); dd[f'sig_{cat}'] = ('below', 'near', 'above')[i] if (pr[i] >= 0.5 and pr[i] - pr[2 - i if i != 1 else 0] >= 0.15) else None
            out_t['decades'].append(dd)
            rows.append([t['id'], t['name']['ru'], k + 1] + [round(dd[x], 2) if isinstance(dd[x], float) else dd[x] for x in ('t_med', 't_p10', 't_p90', 't_norm', 't_anom', 'p_med', 'p_p10', 'p_p90', 'p_norm')] +
                        [round(dd['p_pct'], 0) if dd['p_pct'] is not None else '—'] + [round(v * 100) for v in pt + pp])
        res['territories'].append(out_t)
    (out / 'fc.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    with open(out / 'table.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['id', 'territory', 'decade', 't_median_C', 't_p10', 't_p90', 't_normal', 't_anomaly', 'p_median_mm', 'p_p10', 'p_p90', 'p_normal_mm', 'p_pct_normal',
                                       'P_cold', 'P_near_t', 'P_warm', 'P_dry', 'P_near_p', 'P_wet']); w.writerows(rows)
    print('\n'.join(log)); print(json.dumps(meta, ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--year', type=int, default=2027); ap.add_argument('--month', type=int, default=1)
    ap.add_argument('--init', default='2026-12-01'); ap.add_argument('--cache', default='forecast_cache'); ap.add_argument('--ncache', default='reanalysis_cache'); ap.add_argument('--fixture', action='store_true')
    compute(ap.parse_args())
