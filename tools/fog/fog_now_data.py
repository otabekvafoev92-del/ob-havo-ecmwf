"""Osmon «Tuman · fakt va 6 soatlik prognoz» — the observations (the owner, 25.12.2026; claude/fog-nowcast-tz.md in the project).

The FACT hours: now−4 … now, every hour. Per point (11 airports — METAR; Uzhydromet stations — SYNOP via OGIMET) the report of that hour:
METAR — the report nearest to the hour within 35 minutes; SYNOP — the last report at or before the hour, not older than 3 hours (its own
time goes with it, so a 3-hourly station is never shown as newer than it is). The satellite (Meteosat-9 IODC «Fog» RGB) for every hour.
Nothing is filled in: a point without a report in that window is «no data».

  python fog_now_data.py DIR [--now 2026-12-25T21:00]   → DIR/now.json, DIR/sat_<k>.npy (k = −4 … 0)
The models are fetched by fog_data.py / models.py with --start = now.json «start» (the 3-hour UTC step at or before now: GFS needs it).
"""
import argparse, datetime as dt, json, pathlib, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import facts as FA, obs as OB

TZ = 5
P = lambda s: dt.datetime.fromisoformat(s.replace('Z', ''))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--now', default='', help='local Tashkent hour; default: the current hour')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    utc = dt.datetime.utcnow()
    N = dt.datetime.fromisoformat(a.now) - dt.timedelta(hours=TZ) if a.now else utc.replace(minute=0, second=0, microsecond=0)   # now, UTC, to the hour
    S = N.replace(hour=N.hour - N.hour % 3)                                                                                    # the models' start (UTC)
    hours = list(range(-4, 1))
    pts = []
    try: MS = FA.metar_series(min(utc, N + dt.timedelta(minutes=40)), hours=5)
    except Exception as e: print('METAR unavailable:', e); MS = {}
    for icao, (ru, uz, la, lo) in FA.AIRPORTS.items():
        rs = MS.get(icao, []); ob = {}
        for k in hours:
            t = N + dt.timedelta(hours=k)
            near = [r for r in rs if abs((P(r['time']) - t).total_seconds()) <= 35 * 60]
            if near: r = min(near, key=lambda r: abs((P(r['time']) - t).total_seconds())); ob[str(k)] = dict(time=r['time'], vis=r['vis'], kind=r['kind'], wx=r['wx'])
        pts.append(dict(id=icao, src='METAR', ru=ru, uz=uz, lat=la, lon=lo, obs=ob))
    try: SY = OB.latest(N + dt.timedelta(minutes=30), hours=8, series=True)
    except Exception as e: print('SYNOP unavailable:', e); SY = []
    for s in SY:
        ob = {}
        for k in hours:
            t = N + dt.timedelta(hours=k)
            back = [r for r in s.get('series', []) if t - dt.timedelta(hours=3) <= P(r['time']) <= t + dt.timedelta(minutes=10) and r['vis'] is not None]
            if back: r = back[-1]; ob[str(k)] = dict(time=r['time'], vis=r['vis'], kind=r['kind'], wx=r['ww'] or '')
        # an airport and a station in the same town: both kept (two sources), the station slightly apart on the map
        pts.append(dict(id=s['id'], src='SYNOP', ru=s['ru'], uz=s['uz'], lat=s['lat'], lon=s['lon'], obs=ob))
    sat = {}
    for k in hours:
        t = N + dt.timedelta(hours=k)
        try:
            img, st = FA.satellite(t)
            if img is not None: np.save(out / f'sat_{k}.npy', img); sat[str(k)] = st
        except Exception as e: print('satellite', k, e)
    J = dict(now=f'{N + dt.timedelta(hours=TZ):%Y-%m-%dT%H:%M}', now_utc=f'{N:%Y-%m-%dT%H:%MZ}', start=f'{S + dt.timedelta(hours=TZ):%Y-%m-%dT%H:%M}',
             start_utc=f'{S:%Y-%m-%dT%H:%MZ}', hours=hours, points=pts, sat=sat, made=f'{utc:%Y-%m-%dT%H:%MZ}')
    json.dump(J, open(out / 'now.json', 'w'), ensure_ascii=False, indent=1)
    n = {k: sum(1 for p in pts if str(k) in p['obs']) for k in hours}
    print('points', len(pts), 'with a report per hour', n, 'satellite', sat, 'models start', J['start'], flush=True)


if __name__ == '__main__':
    main()
