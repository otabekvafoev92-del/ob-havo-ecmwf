import datetime as dt, re, requests
S = requests.Session(); S.headers.update({'User-Agent': 'OsmonObHavo/1.0'}); y = dt.datetime.utcnow().date() - dt.timedelta(days=1)
for u in ["https://opendata.dwd.de/weather/nwp/", "https://opendata.dwd.de/weather/nwp/icon/grib/", "https://opendata.dwd.de/weather/nwp/icon/grib/12/",
          "https://opendata.dwd.de/weather/nwp/icon-eps/grib/", "https://dd.weather.gc.ca/today/", "https://dd.weather.gc.ca/today/model_gdps/", "https://dd.weather.gc.ca/today/model_gem_global/",
          f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/", f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/ifs/", f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/ifs/0p1/oper/",
          f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/aifs-ens/", f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z/aifs-ens/0p25/"]:
    try:
        r = S.get(u, timeout=40); names = re.findall(r'href="([^"?#]+)"', r.text); print(u, r.status_code, [n for n in names if not n.startswith(('http', '/', '..'))][:40])
    except Exception as e: print(u, e)
