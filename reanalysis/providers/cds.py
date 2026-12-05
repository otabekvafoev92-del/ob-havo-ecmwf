"""Copernicus Climate Data Store adapter (the only real source). The key comes from the environment (CDSAPI_KEY, optional CDSAPI_URL): nothing secret lives in the code.
Needs `pip install cdsapi xarray netCDF4` and, once, «Accept the licence» on the dataset's page of the CDS account that owns the key."""
import os, datetime as dt, pathlib, tempfile
import numpy as np
from reanalysis.config import settings as S

class NoKey(RuntimeError): pass


def client():
    key = os.environ.get(S.CDS_KEY_ENV)
    if not key: raise NoKey(f'{S.CDS_KEY_ENV} is not set: add the CDS API token as the secret {S.CDS_KEY_ENV} (see reanalysis/README.md)')
    import cdsapi
    return cdsapi.Client(url=os.environ.get(S.CDS_URL_ENV, S.CDS_URL_DEFAULT), key=key, quiet=True, retry_max=3)


def last_available_date(today=None):
    """The last day whose 24 hours (and the 00 UTC of the day after, which closes the precipitation accumulation) can already be in ERA5-Land."""
    today = today or dt.datetime.now(dt.timezone.utc).date(); return today - dt.timedelta(days=S.LATENCY_DAYS)


def _normalise(ds):
    import xarray as xr
    if 'valid_time' in ds.coords and 'time' not in ds.dims: ds = ds.rename({'valid_time': 'time'})
    for extra in ('number', 'expver', 'surface'):
        if extra in ds.coords or extra in ds.variables: ds = ds.drop_vars(extra, errors='ignore')
    if 'lat' in ds.dims: ds = ds.rename({'lat': 'latitude'})
    if 'lon' in ds.dims: ds = ds.rename({'lon': 'longitude'})
    return ds


def fetch_hourly_days(year, month, days, out_path):
    """One request: hourly 2 m temperature and total precipitation for the given days of one month, UTC, the Uzbekistan box → a NetCDF file."""
    c = client(); a = S.AREA
    c.retrieve(S.DATASET_HOURLY, dict(variable=S.VARIABLES, year=str(year), month=f'{month:02d}', day=[f'{d:02d}' for d in days], time=[f'{h:02d}:00' for h in range(24)],
               data_format='netcdf', download_format='unarchived', area=[a['north'], a['west'], a['south'], a['east']]), str(out_path))
    return out_path


def fetch_monthly_means(month, years, out_path):
    """Monthly means for one calendar month over many years (the climatological normal is built from these). total_precipitation here is the mean DAILY total (m/day)."""
    c = client(); a = S.AREA
    c.retrieve(S.DATASET_MONTHLY, dict(product_type='monthly_averaged_reanalysis', variable=S.VARIABLES, year=[str(y) for y in years], month=f'{month:02d}', time='00:00',
               data_format='netcdf', download_format='unarchived', area=[a['north'], a['west'], a['south'], a['east']]), str(out_path))
    return out_path


def open_dataset(path):
    import xarray as xr
    ds = _normalise(xr.open_dataset(path)); ds = ds.load(); ds.close(); return ds
