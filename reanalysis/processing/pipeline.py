"""From a (hourly, UTC) ERA5-Land dataset to the daily area-mean series of every territory. Pure functions: easy to test."""
import datetime as dt
import numpy as np
from reanalysis.processing.units import k_to_c, m_to_mm, deaccumulate, daily
from reanalysis.aggregation.area import wmean


def times_of(ds): return [dt.datetime.fromtimestamp(int(t) / 1e9, dt.timezone.utc).replace(tzinfo=None) for t in ds['time'].values.astype('datetime64[ns]').astype('int64')]


def month_days(y, m):
    d = dt.date(y, m, 1); out = []
    while d.month == m: out.append(d); d += dt.timedelta(days=1)
    return out


def daily_grids(ds, year, month):
    """Daily grids on the LOCAL calendar of the month: (days, tmean, tmin, tmax, precip_mm). Hours are converted UTC → Asia/Tashkent only for grouping; the dataset's time axis is untouched.
    Precipitation: hourly increments from the accumulation (deaccumulate), then summed per local day — the accumulated field is never summed directly."""
    times = times_of(ds); T = k_to_c(ds['t2m'].values); inc = m_to_mm(deaccumulate(ds['tp'].values, times))
    days, tm = daily(T, times, 'mean'); _, tn = daily(T, times, 'min'); _, tx = daily(T, times, 'max'); _, pr = daily(inc, times, 'sum')
    want = month_days(year, month); idx = [days.index(d) if d in days else None for d in want]
    def pick(a): return np.array([a[i] if i is not None else np.full(a.shape[1:], np.nan) for i in idx])
    return want, pick(tm), pick(tn), pick(tx), pick(pr)


def territory_series(grids, W):
    days, tm, tn, tx, pr = grids
    return dict(days=[str(d) for d in days], t=wmean(tm, W), tn=wmean(tn, W), tx=wmean(tx, W), p=wmean(pr, W))


def completeness(series):
    n = len(series['days']); ok = int(np.isfinite(series['t']).sum()), int(np.isfinite(series['p']).sum()); return dict(days=n, t=ok[0], p=ok[1], complete=ok[0] == n and ok[1] == n)
