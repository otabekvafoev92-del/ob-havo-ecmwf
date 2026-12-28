import datetime as dt, re, requests
S = requests.Session(); S.headers.update({'User-Agent': 'OsmonObHavo/1.0'}); y = dt.datetime.utcnow().date() - dt.timedelta(days=1)
def L(u, n=40):
    try: r = S.get(u, timeout=40); names = re.findall(r'href="([^"?#]+)"', r.text); print(u, r.status_code, [x for x in names if not x.startswith(('http', '/', '..'))][:n])
    except Exception as e: print(u, e)
def H(u):
    try: r = S.head(u, timeout=40); print(u, r.status_code, r.headers.get('content-length'))
    except Exception as e: print(u, e)
L("https://opendata.dwd.de/weather/nwp/v1/"); L("https://opendata.dwd.de/weather/nwp/v1/m/"); L("https://opendata.dwd.de/weather/nwp/v1/m/icon/"); L("https://opendata.dwd.de/weather/nwp/v1/m/icon-eps/")
L("https://dd.weather.gc.ca/today/model_gdps/15km/"); L("https://dd.weather.gc.ca/today/model_gdps/15km/00/", 10); L("https://dd.weather.gc.ca/today/model_gdps/15km/00/240/", 6)
b = f"https://data.ecmwf.int/forecasts/{y:%Y%m%d}/00z"
for p in ("aifs-ens/0p25/enfo/{d}000000-360h-enfo-ef.index", "aifs-ens/0p25/enfo/{d}000000-360h-enfo-pf.index", "aifs-ens/0p25/enfo/{d}000000-240h-enfo-ef.index",
          "aifs-ens/0p25/enfo/{d}000000-0h-enfo-cf.index", "ifs/0p1/oper/{d}000000-144h-oper-fc.index", "ifs/0p1/oper/{d}000000-24h-oper-fc.index", "ifs/0p1/oper/{d}000000-90h-oper-fc.index"):
    H(f"{b}/" + p.format(d=f"{y:%Y%m%d}"))
