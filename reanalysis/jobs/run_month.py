"""The monthly job: python -m reanalysis.jobs.run_month out_dir [--month YYYY-MM] [--fixture]
Real data: needs CDSAPI_KEY (the CDS token). --fixture: synthetic data, only for tests and demos; the result is marked synthetic and the job refuses to write it to the folder named `publish`."""
import sys, json, argparse, pathlib, datetime as dt, shutil, tempfile
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
from reanalysis.config import settings as S
from reanalysis.boundaries import uz
from reanalysis.aggregation.area import weights, to_pm180
from reanalysis.processing import pipeline as PL
from reanalysis.processing.units import days_in_month
from reanalysis.climatology import normals as N
from reanalysis.statistics.month import month_stats
from reanalysis.texts.build import caption, conclusion, title
from reanalysis.providers import cds, fixture
from reanalysis.download import fetch as DL
from reanalysis.cache import store
from reanalysis.charts.daily import chart
from reanalysis.maps.choropleth import region_map


def last_full_month(today=None):
    from zoneinfo import ZoneInfo
    today = today or dt.datetime.now(ZoneInfo(S.TZ)).date(); first = today.replace(day=1); last = first - dt.timedelta(days=1); return last.year, last.month


def available(year, month, today=None):
    """(ok, last_available_date): the month is final only when the day AFTER its last day is already in the data (it closes the last accumulation)."""
    la = cds.last_available_date(today); end = PL.month_days(year, month)[-1]; return (end + dt.timedelta(days=1) <= la), la


def load_hourly(year, month, workdir, use_fixture):
    """The hourly dataset from the day before the month to the day after it."""
    import xarray as xr
    if use_fixture: return fixture.hourly(year, month)[0]
    first = dt.date(year, month, 1) - dt.timedelta(days=1); last = PL.month_days(year, month)[-1] + dt.timedelta(days=1); parts = []
    for (y, m, ds_) in ((first.year, first.month, [first.day]), (year, month, [d.day for d in PL.month_days(year, month)]), (last.year, last.month, [last.day])):
        f = pathlib.Path(workdir) / f'era5land_{y}{m:02d}_{ds_[0]:02d}-{ds_[-1]:02d}.nc'
        DL.download(lambda out_path, y=y, m=m, ds_=ds_: cds.fetch_hourly_days(y, m, ds_, out_path), f, need=('t2m', 'tp'))
        parts.append(cds.open_dataset(f))
    return xr.concat(parts, dim='time').sortby('time')


def load_normals(month, W, cache_dir, use_fixture, workdir):
    """{territory: {t, p, years}}: from the cache when the file exists, else built from the monthly means (and cached)."""
    p = pathlib.Path(cache_dir) / f'normals_{S.NORMAL_PERIOD[0]}-{S.NORMAL_PERIOD[1]}_{month:02d}{"_fixture" if use_fixture else ""}.json'
    if p.exists(): return N.load(p)['normals']
    years = list(range(S.NORMAL_PERIOD[0], S.NORMAL_PERIOD[1] + 1))
    if use_fixture: ds = fixture.monthly_normal(month, years)
    else:
        f = pathlib.Path(workdir) / f'era5land_monthly_{month:02d}.nc'; DL.download(lambda out_path: cds.fetch_monthly_means(month, years, out_path), f, need=('t2m', 'tp')); ds = cds.open_dataset(f)
    nm = N.month_normal(ds, month, W); N.save(p, nm, 'fixture' if use_fixture else f'{S.SOURCE_LABEL} monthly means', month); return nm


def run(out, year, month, use_fixture=False, today=None, cache_dir=None, workdir=None, langs=('ru', 'uz', 'en'), force=False):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); cache_dir = cache_dir or S.CACHE_DIR
    ok, la = available(year, month, today)
    if not ok and not use_fixture:
        return dict(status='not_available', last_available=str(la), month=f'{year}-{month:02d}')
    key = f'UZ_{year}-{month:02d}' + ('_fixture' if use_fixture else '')
    hit = store.get(cache_dir, key)
    if hit and hit.get('complete') and not use_fixture and not force: return dict(status='cached', key=key)
    work = pathlib.Path(workdir or tempfile.mkdtemp(prefix='reanalysis_'))
    ds = load_hourly(year, month, work, use_fixture); lats, lons = ds['latitude'].values, to_pm180(ds['longitude'].values)
    regions = uz.load(); terr = [dict(id='UZ', name={l: {'ru': 'Узбекистан', 'uz': 'O‘zbekiston', 'en': 'Uzbekistan'}[l] for l in ('ru', 'uz', 'en')}, geom=uz.country(regions))] + [dict(id=f"R{r['id']}", name=r['name'], geom=r['geom']) for r in regions]
    W = {t['id']: weights(t['geom'], lats, lons) for t in terr}
    nm = load_normals(month, W, cache_dir, use_fixture, work); grids = PL.daily_grids(ds, year, month); upd = dt.datetime.now(dt.timezone.utc)
    from zoneinfo import ZoneInfo
    updated_txt = f"{upd.astimezone(ZoneInfo(S.TZ)):%d.%m.%Y %H:%M}, {S.TZ}"
    series = {t['id']: PL.territory_series(grids, W[t['id']]) for t in terr}; comp = PL.completeness(series['UZ'])
    # daily normals: temperature from the monthly normals of the previous, this and the next month (linear between mid-months, shifted so the month's mean stays the monthly normal);
    # precipitation: the monthly normal spread evenly over the days (ERA5-Land monthly means give no day-by-day climate)
    pm, nx = (month - 2) % 12 + 1, month % 12 + 1
    try: nm_prev, nm_next = load_normals(pm, W, cache_dir, use_fixture, work), load_normals(nx, W, cache_dir, use_fixture, work)
    except Exception as e: print('neighbour normals:', e, flush=True); nm_prev, nm_next = {}, {}
    nd = len(PL.month_days(year, month))
    for tid, s_ in series.items():
        a = (nm.get(tid) or {}).get('t'); b = (nm_prev.get(tid) or {}).get('t'); c = (nm_next.get(tid) or {}).get('t'); pn = (nm.get(tid) or {}).get('p')
        if a is not None:
            xs = np.arange(nd) + 0.5; mid = nd / 2; lp = PL_days_in(year, pm, -1); ln = PL_days_in(year, nx, 1)
            ax_ = [-(lp / 2), mid, nd + ln / 2]; ay = [b if b is not None else a, a, c if c is not None else a]
            cur = np.interp(xs, ax_, ay); cur = cur + (a - cur.mean()); s_['tnorm'] = [float(v) for v in cur]
        else: s_['tnorm'] = [None] * nd
        s_['pnorm'] = [float(pn) / nd if pn is not None else None] * nd
    if not comp['complete'] and not use_fixture: return dict(status='incomplete', completeness=comp)
    results = {}; geoms = {r['id']: next(t['geom'] for t in terr if t['id'] == f"R{r['id']}") for r in regions}
    reg_rows = []
    for t in terr[1:]:
        s = series[t['id']]; st = month_stats(s['days'], s['t'], s['tn'], s['tx'], s['p'], nm.get(t['id']))
        reg_rows.append(dict(id=int(t['id'][1:]), tid=t['id'], name=t['name'], t_mean=st['t_mean'], t_anom=st['t_anom'], p_total=st['p_total'], p_pct=st['p_pct'], p_dev=st['p_dev']))
    period = dict(year=year, month=month, start=str(PL.month_days(year, month)[0]), end=str(PL.month_days(year, month)[-1]))
    for t in terr:
        s = series[t['id']]; st = month_stats(s['days'], s['t'], s['tn'], s['tx'], s['p'], nm.get(t['id']))
        res = dict(territory=dict(id=t['id'], name=t['name']), period=period, source=S.SOURCE_LABEL, dataset=S.DATASET_HOURLY, normal=dict(period=f'{S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]}', dataset=S.DATASET_MONTHLY, years=nm.get(t['id'], {}).get('years'), base_complete=N.complete_base(nm.get(t['id'], {}).get('years', 0)),
                   aggregation='area-weighted mean over the polygon (cell share × cos latitude); daily values on the Asia/Tashkent calendar; precipitation = daily sum of hourly increments'),
                   stats=st, regions=reg_rows if t['id'] == 'UZ' else [], complete=comp['complete'], synthetic=bool(use_fixture), updated=upd.strftime('%Y-%m-%dT%H:%M:%SZ'), tz=S.TZ, licence=S.LICENCE,
                   daily=[dict(date=d, t=_f(s['t'][i]), tn=_f(s['tn'][i]), tx=_f(s['tx'][i]), p=_f(s['p'][i]), t_norm=_f(s['tnorm'][i]) if s['tnorm'][i] is not None else None, p_norm=_f(s['pnorm'][i]) if s['pnorm'][i] is not None else None) for i, d in enumerate(s['days'])])
        res['qa'] = qa(res)
        if res['qa']: print('QA', t['id'], res['qa'], flush=True)
        res['texts'] = {l: dict(title=title(res, l), conclusion=conclusion(res, l), short=caption(res, l, updated_txt)[0], full=caption(res, l, updated_txt)[1]) for l in langs}
        res['images'] = {}
        for l in langs:
            cp = out / f"{t['id']}_chart_{l}.png"; chart(res, s, l, cp, svg=(out / f"{t['id']}_chart_{l}.svg") if t['id'] == 'UZ' else None); res['images'][f'chart_{l}'] = cp.name
        if t['id'] == 'UZ':
            for l in langs:
                for mode in ('t', 'p'):
                    mp = out / f"UZ_map_{mode}_{l}.png"; region_map(res, geoms, l, mp, mode); res['images'][f'map_{mode}_{l}'] = mp.name
        results[t['id']] = res
        (out / f"{t['id']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    index = dict(month=f'{year}-{month:02d}', territories=[dict(id=t['id'], name=t['name']) for t in terr], updated=results['UZ']['updated'], complete=comp['complete'], synthetic=bool(use_fixture), source=S.SOURCE_LABEL)
    (out / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf-8')
    store.put(cache_dir, key, dict(complete=comp['complete'], updated=index['updated']))
    return dict(status='ok', key=key, files=len(list(out.iterdir())))


def PL_days_in(year, month, step):
    import calendar
    y = year + (1 if (step > 0 and month == 1) else -1 if (step < 0 and month == 12) else 0); return calendar.monthrange(y, month)[1]


def qa(res):
    """Consistency checks of the numbers (shown in the JSON, printed in the log)."""
    st, out = res['stats'], []
    if None not in (st.get('t_mean'), st.get('t_norm'), st.get('t_anom')) and abs(round(st['t_mean'], 1) - round(st['t_norm'], 1) - round(st['t_anom'], 1)) > 0.11: out.append('t_anom != t_mean - t_norm')
    ps = [d['p'] for d in res['daily'] if d['p'] is not None]
    if st.get('p_total') is not None and abs(sum(ps) - st['p_total']) > 0.05 * max(1, st['p_total']): out.append('running total != monthly total')
    rg = [r['t_anom'] for r in res.get('regions') or [] if r.get('t_anom') is not None]
    if len(rg) > 3 and len({round(v, 2) for v in rg}) == 1: out.append('all regions have the same temperature anomaly: check the regional aggregation')
    rp = [r['p_pct'] for r in res.get('regions') or [] if r.get('p_pct') is not None]
    if len(rp) > 3 and len({round(v, 1) for v in rp}) == 1: out.append('all regions have the same precipitation %: check the regional aggregation')
    return out


def _f(v): return None if v is None or not np.isfinite(v) else round(float(v), 2)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--month'); ap.add_argument('--fixture', action='store_true'); ap.add_argument('--cache'); ap.add_argument('--force', action='store_true')
    a = ap.parse_args(); y, m = (map(int, a.month.split('-')) if a.month else last_full_month())
    if a.fixture and pathlib.Path(a.out).name == 'publish': sys.exit('refusing: synthetic data never goes to «publish»')
    print(json.dumps(run(a.out, y, m, use_fixture=a.fixture, cache_dir=a.cache, force=a.force), ensure_ascii=False))
