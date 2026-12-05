"""A synthetic ERA5-Land-shaped dataset for tests and for the demo when no CDS key is present. NOT weather: everything made from it is marked synthetic and is never published to the real branch."""
import datetime as dt
import numpy as np
from reanalysis.config import settings as S


def grid():
    a = S.AREA; lats = np.arange(a['north'], a['south'] - 1e-9, -S.GRID).round(2); lons = np.arange(a['west'], a['east'] + 1e-9, S.GRID).round(2); return lats, lons


def hourly(year, month, days_extra=(1, 1), seed=7):
    """Hourly t2m (K) and tp (m, ERA5 accumulation convention) from 00 UTC of the day before the month to 00 UTC of the day after."""
    import xarray as xr
    rng = np.random.RandomState(seed + month); lats, lons = grid(); first = dt.datetime(year, month, 1) - dt.timedelta(days=days_extra[0])
    last = dt.datetime(year + (month == 12), month % 12 + 1, 1) + dt.timedelta(days=days_extra[1])
    times = []; t = first
    while t <= last: times.append(t); t += dt.timedelta(hours=1)
    LA, LO = np.meshgrid(lats, lons, indexing='ij'); base = 8 - 0.9 * (LA - 40) + 0.04 * (LO - 64)       # warmer south and east, colder north
    T = np.empty((len(times), len(lats), len(lons))); P = np.zeros_like(T); inc = np.zeros_like(T)
    storm = np.exp(-(((LA - 40) / 2.2) ** 2 + ((LO - 69) / 2.5) ** 2))
    for i, tm in enumerate(times):
        diurnal = 5 * np.sin((tm.hour + 5 - 9) / 24 * 2 * np.pi); T[i] = 273.15 + base + diurnal + 2 * np.sin(i / 90.0) + 0.3 * rng.randn()
        rain = (rng.rand() < 0.07) * storm * rng.rand() * 0.0012          # m per hour, a few showers a month
        inc[i] = rain
    for i, tm in enumerate(times):                                         # the ERA5 convention: 01..23 = since 00 UTC of that day, 00 = the 24 h that ended at 00 UTC
        h = tm.hour
        P[i] = inc[max(0, i - 23): i + 1].sum(0) if h == 0 else inc[max(0, i - (h - 1)): i + 1].sum(0)
    return xr.Dataset({'t2m': (('time', 'latitude', 'longitude'), T), 'tp': (('time', 'latitude', 'longitude'), P)},
                      coords={'time': np.array(times, dtype='datetime64[ns]'), 'latitude': lats, 'longitude': lons}), inc


def monthly_normal(month, years=range(S.NORMAL_PERIOD[0], S.NORMAL_PERIOD[1] + 1)):
    """Fixture monthly means: a normal 1.2 K colder and a little drier than the fixture's own month, so that anomalies are positive and testable. tp = the mean DAILY total (m/day)."""
    import xarray as xr
    lats, lons = grid(); LA, LO = np.meshgrid(lats, lons, indexing='ij'); base = 8 - 0.9 * (LA - 40) + 0.04 * (LO - 64) - 1.2
    ys = list(years); T = np.array([273.15 + base + 0.2 * np.sin(y) for y in ys]); P = np.array([np.full(base.shape, 0.00045) * (1 + 0.1 * np.sin(y)) for y in ys])
    return xr.Dataset({'t2m': (('time', 'latitude', 'longitude'), T), 'tp': (('time', 'latitude', 'longitude'), P)}, coords={'time': np.array([dt.datetime(y, month, 1) for y in ys], dtype='datetime64[ns]'), 'latitude': lats, 'longitude': lons})
