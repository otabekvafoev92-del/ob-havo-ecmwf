"""Stage 0 of the January-2027 decadal forecast: which ECMWF runs are really there.
- SEAS5 (C3S, CDS «seasonal-original-single-levels», system 51): the December 2026 start, 2 m temperature and total precipitation at the leads that cover January; one hindcast year.
- ECMWF extended range (EC46) through the Open-Meteo seasonal API (ensemble members): the dates it covers.
Writes probe/report.json (no data are kept)."""
import os, json, pathlib, datetime as dt, traceback, urllib.request
OUT = pathlib.Path('probe'); OUT.mkdir(exist_ok=True); rep = {'checked_at': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')}
AREA = [45.8, 55.8, 37.0, 73.3]


def seas5(kind, year, leads):
    import cdsapi, xarray as xr
    c = cdsapi.Client(url=os.environ.get('CDSAPI_URL', 'https://cds.climate.copernicus.eu/api'), key=os.environ['CDSAPI_KEY'], quiet=True)
    f = OUT / f'seas5_{kind}_{year}.grib'
    req = dict(originating_centre='ecmwf', system='51', variable=['2m_temperature', 'total_precipitation'], year=[str(year)], month=['12'], day=['01'], leadtime_hour=[str(h) for h in leads], area=AREA, data_format='grib')
    c.retrieve('seasonal-original-single-levels', req, str(f))
    info = {'request': {k: v for k, v in req.items() if k != 'area'}, 'bytes': f.stat().st_size}
    for short, key in (('t2m', '2t'), ('tp', 'tp')):
        try:
            ds = xr.open_dataset(f, engine='cfgrib', backend_kwargs={'filter_by_keys': {'shortName': key}, 'indexpath': ''})
            v = ds[list(ds.data_vars)[0]]
            info[short] = {'dims': dict(v.sizes), 'members': int(v.sizes.get('number', 1)), 'init': str(ds['time'].values)[:19],
                           'valid_first': str(ds['valid_time'].values.ravel().min())[:19], 'valid_last': str(ds['valid_time'].values.ravel().max())[:19], 'units': v.attrs.get('units'), 'step_type': v.attrs.get('GRIB_stepType')}
        except Exception as e: info[short] = {'error': repr(e)[:300]}
    f.unlink(missing_ok=True); return info


# Jan 1 00 UTC = 744 h after Dec 1 00 UTC; Feb 1 00 UTC = 1488 h (the 24-hourly leads of the daily dataset)
for kind, year in (('forecast', 2026), ('hindcast', 2016)):
    try: rep[f'seas5_{kind}'] = seas5(kind, year, [744, 768, 1488])
    except Exception as e: rep[f'seas5_{kind}'] = {'error': repr(e)[:600], 'trace': traceback.format_exc()[-800:]}
try:
    u = 'https://seasonal-api.open-meteo.com/v1/seasonal?latitude=41.31&longitude=69.28&models=ecmwf_ec46&daily=temperature_2m_mean,precipitation_sum&forecast_days=46&timezone=Asia%2FTashkent'
    j = json.load(urllib.request.urlopen(u, timeout=60)); d = j.get('daily', {})
    rep['ec46_openmeteo'] = {'url': u, 'first': (d.get('time') or [None])[0], 'last': (d.get('time') or [None])[-1], 'n_days': len(d.get('time') or []), 'members': len([k for k in d if k.startswith('temperature_2m_mean')]), 'keys': list(d)[:6]}
except Exception as e: rep['ec46_openmeteo'] = {'error': repr(e)[:400]}
(OUT / 'report.json').write_text(json.dumps(rep, indent=1, default=str)); print(json.dumps(rep, indent=1, default=str))
