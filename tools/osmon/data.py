"""Osmon · one extract per ECMWF IFS cycle for all Osmon points (district centres, cities, mountains).
The global files are read once per cycle (only the byte ranges of the needed fields), never per user.

  python data.py out [--points points.json] [--res 0p1]
  → out/ifs_points.json : run, res, steps, valid times, per point the series of every parameter (SI units as in GRIB)
  → out/probe.json      : when ECMWF published the 0.1° and 0.25° runs of the last two days (first and last step), for the availability report

The run: the newest 00/12 UTC run whose 360 h step is published at 0.1° (3-hourly to 144 h, 6-hourly to 360 h).
If no 0.1° run of the last 36 hours is complete, the 0.25° run is used, and the resolution is written into the file (each picture prints it)."""
import argparse, datetime as dt, email.utils, json, pathlib, sys, time
import numpy as np, requests

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'ecmwf')); import ifs

PARAMS = ['2t', '2d', '10u', '10v', '10fg', 'mx2t', 'mn2t', 'tcc', 'lcc', 'mcc', 'hcc', 'tp', 'sf', 'sd', 'rsn', 'msl', 'ptype']
ALIAS = {'10fg': ['10fg3', '10fg6', '10fg'], 'mx2t': ['mx2t3', 'mx2t6'], 'mn2t': ['mn2t3', 'mn2t6']}


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def published(run, step, res):
    try:
        r = requests.head(ifs.url(run, step, res) + '.index', timeout=30)
        if r.ok: return email.utils.parsedate_to_datetime(r.headers['Last-Modified']).strftime('%Y-%m-%dT%H:%MZ') if 'Last-Modified' in r.headers else 'yes'
    except requests.RequestException: pass
    return None


def probe(now):
    out = []
    r0 = now.replace(minute=0, second=0, microsecond=0); r0 -= dt.timedelta(hours=r0.hour % 6)
    for k in range(9):
        run = r0 - dt.timedelta(hours=6 * k); last = ifs.all_steps(run)[-1]
        row = dict(run=f'{run:%Y-%m-%d %H}z', last_step=last)
        for res in ('0p1', '0p25'): row[res] = dict(first=published(run, 0, res), last=published(run, last, res))
        out.append(row); log('probe', row)
    return out


def choose(now):
    for res in ('0p1', '0p25'):
        run = now.replace(minute=0, second=0, microsecond=0); run -= dt.timedelta(hours=run.hour % 12)
        for _ in range(4):
            if published(run, 360, res): return run, res
            log(res, 'incomplete:', f'{run:%Y-%m-%d %H}z'); run -= dt.timedelta(hours=12)
    raise RuntimeError('no complete IFS run in the last 36 h')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--points', default=str(pathlib.Path(__file__).with_name('points.json')))
    ap.add_argument('--no-probe', action='store_true'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    if not a.no_probe: json.dump(dict(checked=f'{now:%Y-%m-%dT%H:%MZ}', runs=probe(now)), open(out / 'probe.json', 'w'), indent=1)
    P = json.load(open(a.points))['points']; pts = [(p['lat'], p['lon']) for p in P]
    run, res = choose(now); steps = ifs.all_steps(run)
    t0 = time.time(); log('run', run, res, len(steps), 'steps ×', len(PARAMS), 'params')
    A = ifs.points(run, steps, PARAMS, pts, res, alias=ALIAS); Z = ifs.orography(run, pts, res)
    log(f'downloaded in {time.time() - t0:.0f} s')
    rec = dict(run=f'{run:%Y-%m-%dT%H:%MZ}', res=res, steps=steps, made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}', fetch_s=round(time.time() - t0),
               params=PARAMS, points=[])
    for j, p in enumerate(P):
        rec['points'].append(dict(p, z=None if Z is None else round(float(Z[j]), 1),
                                  data={k: [None if not np.isfinite(v) else round(float(v), 5) for v in A[k][:, j]] for k in PARAMS}))
    json.dump(rec, open(out / 'ifs_points.json', 'w'), ensure_ascii=False)
    log('saved', len(P), 'points')


if __name__ == '__main__':
    main()
