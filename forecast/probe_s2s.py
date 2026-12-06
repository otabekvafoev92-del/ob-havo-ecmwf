"""Which ECMWF S2S reforecast «model version» dates exist in ECDS near the current EC46 run (one small request per candidate date)."""
import os, json, pathlib, datetime as dt, traceback
import cdsapi
OUT = pathlib.Path('probe'); OUT.mkdir(exist_ok=True); rep = {'checked_at': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'tries': []}
c = cdsapi.Client(url='https://ecds.ecmwf.int/api', key=os.environ['CDSAPI_KEY'], quiet=True, retry_max=5)
for d in ['2026-12-03', '2026-11-30', '2026-12-07', '2026-11-26', '2026-11-23']:
    y, m, dd = d.split('-'); f = OUT / f's2s_{d}.grib'
    req = dict(origin=['ecmwf'], year=[y], month=[m], day=[dd], time=['00:00'], hyear=['2025'], hmonth=[m], hday=[dd], level_type='single_level', variable=['2_m_temperature'],
               forecast_type=['control_forecast'], leadtime_hour=['696_720'], area=[46.5, 55, 36.5, 74], data_format='grib')
    try:
        c.retrieve('s2s-reforecasts', req, str(f)); rep['tries'].append({'model_version': d, 'ok': True, 'bytes': f.stat().st_size}); f.unlink(missing_ok=True); break
    except Exception as e: rep['tries'].append({'model_version': d, 'ok': False, 'error': repr(e)[:300]})
(OUT / 'report_s2s.json').write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))
