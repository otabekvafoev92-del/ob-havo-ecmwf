"""The decades of the target month that the ECMWF extended range (EC46) covers in full, calibrated with its own reforecasts (S2S, ECDS).

  python -m forecast.ec46 out_dir [--year 2027 --month 1] [--mv 2026-12-03] [--cache forecast_cache]

  real time : Open-Meteo seasonal API, model ecmwf_ec46 (the latest daily run, 51 members), daily mean 2 m temperature and precipitation sums,
              on a 0.5° grid of points inside Uzbekistan; area-weighted per territory (cell share × cos latitude).
  reforecast: ECDS «s2s-reforecasts», origin ECMWF, model version --mv (Mondays and Thursdays), hindcast years = the 20 years before, 11 members
              (control + 10 perturbed), daily-averaged 2 m temperature and accumulated precipitation, the same target dates.
  Bias and probabilities as in forecast/seas5.py: anomaly against the reforecast mean of the same decade, put on the ERA5-Land 1991–2020 normal;
  terciles of the reforecast distribution. Skill: correlation of the reforecast ensemble mean with ERA5 (Open-Meteo archive) for the same decades.
Writes ec46.json; a decade the run does not cover in full is «not covered»."""
import os, json, argparse, pathlib, datetime as dt, calendar, urllib.request, urllib.parse, urllib.error, time
import numpy as np
from reanalysis.config import settings as S
from reanalysis.boundaries import uz
from reanalysis.aggregation.area import weights, wmean, to_pm180
from forecast.seas5 import decades

AREA = [46.5, 55.0, 36.5, 74.0]


def get(url, tries=9):
    """Open-Meteo with patience: 429 (the shared runner IPs hit the per-minute limit) waits a full minute and more; 400 is not retried."""
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(url, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code == 400 or i == tries - 1: raise
            time.sleep(65 * (i + 1) if e.code == 429 else 8 * (i + 1))
        except Exception:
            if i == tries - 1: raise
            time.sleep(8 * (i + 1))


def realtime(points, start, end):
    """{(lat, lon): {'days': [...], 't': (members, days), 'p': (members, days)}} from Open-Meteo (ecmwf_ec46)."""
    out = {}; var = 'temperature_2m_mean,precipitation_sum,snowfall_sum'
    for i in range(0, len(points), 25):
        ch = points[i:i + 25]
        q = dict(latitude=','.join(f'{a:.2f}' for a, _ in ch), longitude=','.join(f'{b:.2f}' for _, b in ch), models='ecmwf_ec46', daily=var, start_date=start, end_date=end, timezone='Asia/Tashkent')
        try: J = get('https://seasonal-api.open-meteo.com/v1/seasonal?' + urllib.parse.urlencode(q))
        except urllib.error.HTTPError as e:
            if e.code != 400 or 'snowfall' not in var: raise
            var = 'temperature_2m_mean,precipitation_sum'; print('snowfall_sum not offered: snow from temperature + precipitation', flush=True); q['daily'] = var
            J = get('https://seasonal-api.open-meteo.com/v1/seasonal?' + urllib.parse.urlencode(q))
        J = J if isinstance(J, list) else [J]; time.sleep(3)
        for (a, b), j in zip(ch, J):
            d = j['daily']; arr = lambda pre: np.array([[np.nan if v is None else v for v in d[k]] for k in sorted(k for k in d if k.startswith(pre))], float)
            t, p = arr('temperature_2m_mean'), arr('precipitation_sum'); sn = arr('snowfall_sum') if any(k.startswith('snowfall_sum') for k in d) else None
            if sn is None or sn.shape != t.shape: sn = np.where((p >= 1.0) & (t <= 1.0), p * 0.7, 0.0)   # cm of snow ≈ 0.7 × mm when it is cold enough (no model snowfall)
            out[(a, b)] = dict(days=d['time'], t=t, p=p, s=sn)
    return out


def reforecast(mv, year, month, n, cache):
    """Daily 2 m temperature (°C) and daily precipitation (mm) of the reforecasts: arrays (hyear, member, day, lat, lon) for the days of the target month the leads reach."""
    import cdsapi, xarray as xr
    mvd = dt.date.fromisoformat(mv); hyears = list(range(mvd.year - 20, mvd.year)); d0 = dt.date(year, month, 1)
    lead0 = (d0 - mvd).days; days = list(range(max(lead0, 1), min(lead0 + n, 46)))                     # the days (since the start) of the target month inside 46 days
    c = cdsapi.Client(url='https://ecds.ecmwf.int/api', key=os.environ['CDSAPI_KEY'], quiet=True, retry_max=500, sleep_max=60)
    files = {}
    for var, lt in (('2_m_temperature', [f'{d * 24}_{d * 24 + 24}' for d in days]), ('total_precipitation', [str(h) for h in range(days[0] * 24, (days[-1] + 1) * 24 + 1, 24)])):
        for ft in ('control_forecast', 'perturbed_forecast'):
            f = pathlib.Path(cache) / f's2s_{mv}_{year}-{month:02d}_{var}_{ft}.grib'; old = pathlib.Path(cache) / f's2s_{mv}_{var}_{ft}.grib'
            if month == 1 and not f.exists() and old.exists(): old.rename(f)
            if not (f.exists() and f.stat().st_size > 1000):
                req = dict(origin=['ecmwf'], year=[str(mvd.year)], month=[f'{mvd.month:02d}'], day=[f'{mvd.day:02d}'], time=['00:00'], hyear=[str(y) for y in hyears], hmonth=[f'{mvd.month:02d}'],
                           hday=[f'{mvd.day:02d}'], level_type='single_level', variable=[var], forecast_type=[ft], leadtime_hour=lt, area=AREA, data_format='grib')
                print('reforecast', var, ft, len(hyears), 'years', len(lt), 'leads', flush=True); c.retrieve('s2s-reforecasts', req, str(f))
            files[(var, ft)] = f
    def load(var, short):
        arrs = []
        for ft in ('control_forecast', 'perturbed_forecast'):
            ds = xr.open_dataset(files[(var, ft)], engine='cfgrib', backend_kwargs={'indexpath': ''}); v = ds[list(ds.data_vars)[0]]
            if 'number' not in v.dims: v = v.expand_dims('number')
            tdim = 'time' if 'time' in v.dims else [d for d in v.dims if 'time' in d][0]
            arrs.append(v.transpose(tdim, 'number', 'step', 'latitude', 'longitude'))
        a = xr.concat(arrs, dim='number'); return a
    T = load('2_m_temperature', '2t'); P = load('total_precipitation', 'tp')
    t = T.values - 273.15; pacc = P.values * (1000.0 if float(np.nanmax(P.values)) < 5 else 1.0)          # m → mm when it is in metres (units checked here)
    p = np.diff(pacc, axis=2)                                                                            # daily totals from the 00 UTC accumulations
    return dict(t=t, p=p, lats=T['latitude'].values, lons=to_pm180(T['longitude'].values), hyears=hyears, members=int(T.sizes['number']), day_of_month=[d - lead0 + 1 for d in days])


_OBS = {}


def era5_obs(points_w, hyears, month, D):
    """ERA5 (Open-Meteo archive) decade means/totals for each hindcast year at the territory's weighted points (for the skill)."""
    pts = list(points_w); out = {}
    for y in hyears:
        n = calendar.monthrange(y, month)[1]; need = [pt for pt, _w in pts if (y, pt) not in _OBS]
        for i in range(0, len(need), 50):
            ch = need[i:i + 50]
            q = dict(latitude=','.join(f'{a:.2f}' for a, _ in ch), longitude=','.join(f'{b:.2f}' for _, b in ch), start_date=f'{y}-{month:02d}-01', end_date=f'{y}-{month:02d}-{n:02d}', daily='temperature_2m_mean,precipitation_sum', timezone='Asia/Tashkent')
            J = get('https://archive-api.open-meteo.com/v1/archive?' + urllib.parse.urlencode(q)); J = J if isinstance(J, list) else [J]; time.sleep(3)
            for pt, j in zip(ch, J): _OBS[(y, pt)] = (j['daily']['temperature_2m_mean'], j['daily']['precipitation_sum'])
        w = np.array([w_ for _, w_ in pts]); w = w / w.sum()
        tt = np.array([_OBS[(y, pt)][0] for pt, _w in pts], float); pp = np.array([_OBS[(y, pt)][1] for pt, _w in pts], float)
        out[y] = [(float(np.nansum(w * np.nanmean(tt[:, a - 1:b], axis=1))), float(np.nansum(w * np.nansum(pp[:, a - 1:b], axis=1)))) for a, b in D]
    return out


def run(a):
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); cache = pathlib.Path(a.cache); cache.mkdir(parents=True, exist_ok=True)
    n = calendar.monthrange(a.year, a.month)[1]; D = decades(n)
    regions = uz.load(); terr = [dict(id='UZ', name={'ru': 'Узбекистан', 'uz': 'O‘zbekiston', 'en': 'Uzbekistan'}, geom=uz.country(regions))] + [dict(id=f"R{r['id']}", name=r['name'], geom=r['geom']) for r in regions]
    # real time on a 0.5° grid
    gl = np.round(np.arange(45.75, 36.99, -0.5), 2); go = np.round(np.arange(55.75, 73.5, 0.5), 2); WG = {t['id']: weights(t['geom'], gl, go) for t in terr}
    mask = sum(WG.values()) > 0; points = [(float(gl[i]), float(go[j])) for i, j in zip(*np.where(mask))]
    today = dt.date.today(); start = max(dt.date(a.year, a.month, 1), today + dt.timedelta(days=1)).isoformat(); end = f'{a.year}-{a.month:02d}-{n:02d}'
    RT = realtime(points, start, end); any_ = next(iter(RT.values())); rdays = any_['days']; members = any_['t'].shape[0]
    rdom = [int(d[-2:]) for d in rdays if d[:7] == f'{a.year}-{a.month:02d}']; ri = {dd: i for i, dd in enumerate(rdom)}
    covered = [k for k, (x, y) in enumerate(D) if all(dd in ri and np.isfinite(any_['t'][:, ri[dd]]).all() for dd in range(x, y + 1))]
    # the daily fields for the «movement» video: ensemble mean rain/snow and the chance of snow, at every grid point
    r2 = lambda v: [round(float(x), 2) for x in v]
    daily = dict(days=rdays, lats=[float(x) for x in gl], lons=[float(x) for x in go], points=[[a_, b_] for a_, b_ in points], w_uz=[float(WG['UZ'][list(gl).index(a_), list(go).index(b_)]) for a_, b_ in points],
                 p=[r2(np.nanmean(RT[pt]['p'], axis=0)) for pt in points], s=[r2(np.nanmean(RT[pt]['s'], axis=0)) for pt in points], ps=[r2((RT[pt]['s'] >= 0.5).mean(axis=0)) for pt in points],
                 pr=[r2((RT[pt]['p'] >= 1.0).mean(axis=0)) for pt in points], t=[r2(np.nanmedian(RT[pt]['t'], axis=0)) for pt in points], members=int(any_['t'].shape[0]))
    (out / f'ec46daily_{a.year}-{a.month:02d}.json').write_text(json.dumps(daily, separators=(',', ':')), encoding='utf-8')
    log = [f'EC46 real time: {members} members, days {rdays[0]}..{rdays[-1]}, decades covered in full: {[k + 1 for k in covered]}']
    # reforecasts
    RF = reforecast(a.mv, a.year, a.month, n, cache); log.append(f"S2S reforecasts {a.mv}: years {RF['hyears'][0]}–{RF['hyears'][-1]}, {RF['members']} members, days of month {RF['day_of_month'][0]}..{RF['day_of_month'][-1]}")
    WR = {t['id']: weights(t['geom'], RF['lats'], RF['lons']) for t in terr}
    # normals (ERA5-Land, the same as the reanalysis)
    from reanalysis.jobs.run_month import load_normals
    import tempfile
    el = np.round(np.arange(S.AREA['south'], S.AREA['north'] + 1e-6, S.GRID), 2)[::-1]; eo = np.round(np.arange(S.AREA['west'], S.AREA['east'] + 1e-6, S.GRID), 2)
    WE = {t['id']: weights(t['geom'], el, eo) for t in terr}; pm, nx = (a.month - 2) % 12 + 1, a.month % 12 + 1; work = tempfile.mkdtemp()
    NM = {m: load_normals(m, WE, a.ncache, False, work) for m in (pm, a.month, nx)}
    dp = calendar.monthrange(a.year - (1 if a.month == 1 else 0), pm)[1]; dn = calendar.monthrange(a.year + (1 if a.month == 12 else 0), nx)[1]
    res = dict(meta=dict(model='ECMWF EC46 (extended range)', run=dt.date.today().isoformat(), source_realtime='Open-Meteo seasonal API · ecmwf_ec46', source_reforecast=f'ECDS s2s-reforecasts · ECMWF model version {a.mv}',
                         members=members, reforecast_years=f"{RF['hyears'][0]}–{RF['hyears'][-1]}", reforecast_members=RF['members'], first_day=rdays[0], last_day=rdays[-1], covered=[k + 1 for k in covered],
                         normal='ERA5-Land 1991–2020', year=a.year, month=a.month, updated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')), decades=[], territories=[], log=log)
    for x, y in D: res['decades'].append(dict(start=f'{a.year}-{a.month:02d}-{x:02d}', end=f'{a.year}-{a.month:02d}-{y:02d}', days=y - x + 1, covered=(D.index((x, y)) in covered)))
    dom = RF['day_of_month']
    for t in terr:
        w = WG[t['id']]; idx = [(i, j) for i, j in zip(*np.where(w > 0))]; wv = np.array([w[i, j] for i, j in idx]); wv = wv / wv.sum()
        ft = np.einsum('k,kmd->md', wv, np.stack([RT[(float(gl[i]), float(go[j]))]['t'] for i, j in idx])); fp = np.einsum('k,kmd->md', wv, np.stack([RT[(float(gl[i]), float(go[j]))]['p'] for i, j in idx]))
        ht = wmean(RF['t'], WR[t['id']]); hp = wmean(RF['p'], WR[t['id']])                                       # (hyear, member, day)
        aa, bb, cc = NM[a.month][t['id']]['t'], NM[pm][t['id']]['t'], NM[nx][t['id']]['t']; xs = np.arange(n) + 0.5
        tn = np.interp(xs, [-dp / 2, n / 2, n + dn / 2], [bb, aa, cc]); tn = tn + (aa - tn.mean()); pnd = NM[a.month][t['id']]['p'] / n
        obs = era5_obs([((float(gl[i]), float(go[j])), w[i, j]) for i, j in idx], RF['hyears'], a.month, D) if t['id'] in ('UZ',) or a.skill_all else None
        rows = []
        for k, (x, y) in enumerate(D):
            if k not in covered or not all(dd in dom for dd in range(x, y + 1)): rows.append(None); continue
            fi = [ri[dd] for dd in range(x, y + 1)]; hi = [dom.index(dd) for dd in range(x, y + 1)]
            f_dec = np.nanmean(ft[:, fi], axis=1); fpd = np.nansum(fp[:, fi], axis=1); h_dec = np.nanmean(ht[:, :, hi], axis=2); hpd = np.clip(np.nansum(hp[:, :, hi], axis=2), 0, None)
            tnorm = float(np.mean(tn[x - 1:y])); pnorm = pnd * (y - x + 1)
            ta = f_dec - np.nanmean(h_dec); hm = np.nanmean(hpd); pa = pnorm * fpd / hm if hm > 0.05 else fpd
            tq = np.nanpercentile(h_dec, [100 / 3, 200 / 3]); pq = np.nanpercentile(hpd, [100 / 3, 200 / 3])
            pt = [float(np.mean(f_dec < tq[0])), float(np.mean((f_dec >= tq[0]) & (f_dec <= tq[1]))), float(np.mean(f_dec > tq[1]))]
            pp = [float(np.mean(fpd < pq[0])), float(np.mean((fpd >= pq[0]) & (fpd <= pq[1]))), float(np.mean(fpd > pq[1]))]
            q = lambda v, p_: float(np.nanpercentile(v, p_))
            dd = dict(t_med=tnorm + q(ta, 50), t_p10=tnorm + q(ta, 10), t_p90=tnorm + q(ta, 90), t_norm=tnorm, t_anom=q(ta, 50), p_med=q(pa, 50), p_p10=q(pa, 10), p_p90=q(pa, 90), p_norm=pnorm,
                      p_pct=(q(pa, 50) / pnorm * 100) if pnorm > 0.05 else None, prob_t=pt, prob_p=pp)
            for cat, pr in (('t', pt), ('p', pp)):
                i = int(np.argmax(pr)); dd[f'sig_{cat}'] = ('below', 'near', 'above')[i] if (pr[i] >= 0.5 and pr[i] - pr[2 - i if i != 1 else 0] >= 0.15) else None
            sd = np.stack([(RT[(float(gl[i]), float(go[j]))]['s'][:, fi] >= 0.5).sum(axis=1) for i, j in idx])         # (point, member) snow days ≥ 0.5 cm
            sc = np.stack([np.nansum(RT[(float(gl[i]), float(go[j]))]['s'][:, fi], axis=1) for i, j in idx])
            dd['snow_prob'] = float(np.sum(wv * (sd >= 1).mean(axis=1))); dd['snow_days'] = float(np.sum(wv * np.median(sd, axis=1))); dd['snow_cm'] = float(np.sum(wv * np.median(sc, axis=1)))
            dd['snow_p90_days'] = float(np.sum(wv * np.percentile(sd, 90, axis=1)))
            if obs:
                hm_t = np.nanmean(h_dec, axis=1); hm_p = np.nanmean(hpd, axis=1); ot = np.array([obs[yy][k][0] for yy in RF['hyears']]); op = np.array([obs[yy][k][1] for yy in RF['hyears']])
                dd['skill_t_r'] = float(np.corrcoef(hm_t, ot)[0, 1]); dd['skill_p_r'] = float(np.corrcoef(hm_p, op)[0, 1])
            rows.append(dd)
        res['territories'].append(dict(id=t['id'], name=t['name'], decades=rows))
    (out / f'ec46_{a.year}-{a.month:02d}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8'); print('\n'.join(log))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--year', type=int, default=2027); ap.add_argument('--month', type=int, default=1); ap.add_argument('--mv', default='2026-12-03')
    ap.add_argument('--cache', default='forecast_cache'); ap.add_argument('--ncache', default='reanalysis_cache'); ap.add_argument('--skill-all', dest='skill_all', action='store_true'); run(ap.parse_args())
