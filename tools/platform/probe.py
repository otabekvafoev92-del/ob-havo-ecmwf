"""Platform 5.0 · which model sources answer from a GitHub runner, and what they publish (read-only, a few HEAD/GET requests each)."""
import datetime as dt, json, re, requests
S = requests.Session(); S.headers.update({'User-Agent': 'OsmonObHavo/1.0'}); out = {}
def head(u):
    try: r = S.get(u, timeout=40, stream=True); return r.status_code, int(r.headers.get('content-length') or 0)
    except Exception as e: return str(e)[:60], 0
def listing(u, pat, n=8):
    try:
        r = S.get(u, timeout=40); return r.status_code, sorted(set(re.findall(pat, r.text)))[-n:]
    except Exception as e: return str(e)[:60], []
today = dt.datetime.utcnow().date(); y = today - dt.timedelta(days=1)
out['ecmwf_ifs_0p25'] = head(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/ifs/0p25/oper/{y:%Y%m%d}000000-360h-oper-fc.index")
out['ecmwf_ifs_0p1'] = head(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/ifs/0p1/oper/{y:%Y%m%d}000000-144h-oper-fc.index")
out['ecmwf_ens'] = head(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/ifs/0p25/enfo/{y:%Y%m%d}000000-360h-enfo-ef.index")
out['ecmwf_aifs_single'] = head(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/aifs-single/0p25/oper/{y:%Y%m%d}000000-360h-oper-fc.index")
out['ecmwf_aifs_ens_dir'] = listing(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/", r'href="([a-z\-]+)/"')
out['ecmwf_aifs_ens'] = head(f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/aifs-ens/0p25/enfo/{y:%Y%m%d}000000-360h-enfo-ef.index")
out['gfs'] = head(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{y:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.0p25.f384.idx")
out['gefs'] = head(f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{y:%Y%m%d}/00/atmos/pgrb2ap5/gep01.t00z.pgrb2a.0p50.f384.idx")
out['icon_global_t2m'] = listing("https://opendata.dwd.de/weather/nwp/icon/grib/00/t_2m/", r'href="([^"]+regular-lat-lon[^"]+)"', 3)
out['icon_global_t2m_icosa'] = listing("https://opendata.dwd.de/weather/nwp/icon/grib/00/t_2m/", r'href="(icon_global_icosahedral[^"]+_(?:000|180)_T_2M[^"]*)"', 3)
out['icon_eps_dir'] = listing("https://opendata.dwd.de/weather/nwp/icon-eps/grib/00/", r'href="([a-z0-9_]+)/"', 30)
out['icon_eps_t2m'] = listing("https://opendata.dwd.de/weather/nwp/icon-eps/grib/00/t_2m/", r'href="([^"]+)"', 3)
out['gem_gdps_dir'] = listing("https://dd.weather.gc.ca/model_gem_global/15km/grib2/lat_lon/00/", r'href="(\d{3})/"', 4)
out['gem_gdps_today'] = listing(f"https://dd.weather.gc.ca/today/model_gem_global/15km/grib2/lat_lon/00/240/", r'href="([^"]+TMP_TGL_2[^"]+)"', 2)
out['geps_dir'] = listing("https://dd.weather.gc.ca/ensemble/geps/grib2/raw/00/", r'href="(\d{3})/"', 4)
out['geps_today'] = listing("https://dd.weather.gc.ca/today/ensemble/geps/grib2/raw/00/384/", r'href="([^"]+TMP_TGL_2m[^"]+)"', 2)
out['ukmo_global_s3'] = head("https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/?list-type=2&max-keys=5&prefix=global-deterministic-10km/")
out['ogimet_synop'] = head("https://www.ogimet.com/cgi-bin/getsynop?block=38&begin=" + f"{y:%Y%m%d}0000")
out['metar_awc'] = head("https://aviationweather.gov/api/data/metar?ids=UTTT&format=json")
print(json.dumps(out, indent=1, default=str)); json.dump(out, open('/tmp/probe.json', 'w'), indent=1, default=str)
