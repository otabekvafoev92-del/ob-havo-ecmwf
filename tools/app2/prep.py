"""Helpers of the mini-app data job (branch app2).
  python3 tools/app2/prep.py points OUT.json            the places + mountains for the ensemble: [[id, lon, lat], …]
  python3 tools/app2/prep.py oro RUN RES OUT.json       the model terrain height (m) at the nearest grid node of every place / mountain
  python3 tools/app2/prep.py stations IN.json OUT.json  the station catalog: WMO (names from make_stations.py, height from NOAA's list) + airports (ICAO)
"""
import json, pathlib, re, sys, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parents[2]
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}
AIR = {   # the same airports as OSMON LIVE (tools/live3d/live_now.py): ICAO → place, region
    'UZTT': ('Toshkent', 'Toshkent shahri', 41.258, 69.281), 'UZFN': ('Namangan', 'Namangan viloyati', 40.984, 71.557),
    'UZFA': ('Andijon', 'Andijon viloyati', 40.727, 72.294), 'UZFF': ('Farg‘ona', 'Farg‘ona viloyati', 40.359, 71.745),
    'UZSS': ('Samarqand', 'Samarqand viloyati', 39.700, 66.984), 'UZSB': ('Buxoro', 'Buxoro viloyati', 39.775, 64.483),
    'UZSA': ('Navoiy', 'Navoiy viloyati', 40.117, 65.171), 'UZSK': ('Qarshi', 'Qashqadaryo viloyati', 38.803, 65.774),
    'UZST': ('Termiz', 'Surxondaryo viloyati', 37.287, 67.310), 'UZNU': ('Urganch', 'Xorazm viloyati', 41.584, 60.642),
    'UZNN': ('Nukus', 'Qoraqalpog‘iston Respublikasi', 42.488, 59.623)}
MOUNTAIN = ['38816', '38818']   # Minchuqur, Oqrabot: their «fog» is the cloud on the mountain (OSMON LIVE rule)


def pts():
    D = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_directory.json'))
    L = json.load(open(ROOT / 'tools' / 'mountains' / 'locations.json'))['locations']
    return [[p['id'], p['lon'], p['lat']] for p in D['places'] if p.get('lat') is not None] + [['m-' + l['id'], l['lon'], l['lat']] for l in L if l['country'] == 'UZ']


def main():
    cmd = sys.argv[1]
    if cmd == 'points':
        json.dump(pts(), open(sys.argv[2], 'w'))
    elif cmd == 'oro':
        sys.path.insert(0, str(ROOT / 'tools' / 'ecmwf')); import ifs
        run = dt.datetime.fromisoformat(sys.argv[2].replace('Z', '')); P = pts()
        Z = ifs.orography(run, [(p[2], p[1]) for p in P], sys.argv[3])
        json.dump({} if Z is None else {p[0]: round(float(z)) for p, z in zip(P, Z)}, open(sys.argv[4], 'w'))
        print('terrain heights', 0 if Z is None else len(Z))
    elif cmd == 'stations':
        import requests
        S = json.load(open(sys.argv[2])); el = {}
        try:
            for l in requests.get('https://tgftp.nws.noaa.gov/data/nsd_bbsss.txt', headers=UA, timeout=60).text.splitlines():
                f = l.split(';')
                if len(f) > 11 and f[0] == '38' and re.fullmatch(r'-?\d+', f[11].strip() or 'x'): el[f[0] + f[1]] = int(f[11])
        except Exception as e: print('NOAA heights:', e)
        out = [dict(id=k, kind='synop', wmo=k, uz=v['uz'], region=v['region'], lat=v['lat'], lon=v['lon'], elev=el.get(k), mountain=k in MOUNTAIN) for k, v in S.items()]
        out += [dict(id=k, kind='metar', icao=k, uz=v[0], region=v[1], lat=v[2], lon=v[3], elev=None, mountain=False) for k, v in AIR.items()]
        json.dump(out, open(sys.argv[3], 'w'), ensure_ascii=False)
        print(len(out), 'stations,', sum(1 for o in out if o['elev'] is not None), 'with a height')


if __name__ == '__main__':
    main()
