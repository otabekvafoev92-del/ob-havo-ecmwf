"""Osmon Weather Radar · the fields of one IFS run for one box, downloaded ONCE per run and reused by every video of the box.

  python3 tools/radar/fetch.py out.npz [--box 44,30,86,52]
  → npz: run (ISO), res, steps (h), lat, lon (ascending), tp (m, accumulated from the run start), tcc (%), ptype (WMO code table 4.201),
         params (what the run really had at step 3 — so a missing field is reported, never invented)
The run: the newest 00/12 UTC run complete to 360 h at 0.1° (else 0.25°) — data.choose(). Only the byte ranges of the needed fields."""
import argparse, datetime as dt, json, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'osmon')]
import ifs, data

WANT = ['tp', 'sf', 'tcc', 'ptype', 'cp', 'mucape', '2t', '10u', '10v', '2d', '10fg', 'u@700', 'v@700']   # u/v 700 hPa: the compass's steering flow   # 10fg: the model's 10 m gust (Wind Engine 7.0)   # 2d: the fog film's calculated visibility   # 10 m wind: the sound


def decode(msg, box):
    import eccodes
    g = eccodes.codes_new_from_message(msg)
    try:
        ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj')
        la1, la2 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'latitudeOfLastGridPointInDegrees')
        lo1, dlo = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees'), eccodes.codes_get(g, 'iDirectionIncrementInDegrees')
        v = eccodes.codes_get_values(g).reshape(nj, ni)
        miss = eccodes.codes_get(g, 'missingValue') if eccodes.codes_is_defined(g, 'missingValue') else None
    finally: eccodes.codes_release(g)
    lats = np.linspace(la1, la2, nj); lons = (lo1 + dlo * np.arange(ni) + 180) % 360 - 180
    ix = np.where((lons >= box[0]) & (lons <= box[2]))[0]; iy = np.where((lats >= box[1]) & (lats <= box[3]))[0]
    ix = ix[np.argsort(lons[ix])]; iy = iy[np.argsort(lats[iy])]
    out = v[np.ix_(iy, ix)].astype(np.float32)
    if miss is not None: out[out == miss] = np.nan
    return lats[iy], lons[ix], out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--box', default='44,30,86,52'); ap.add_argument('--run', default=''); ap.add_argument('--res', default=''); ap.add_argument('--maxstep', type=int, default=360)
    ap.add_argument('--every', type=int, default=3); ap.add_argument('--params', default=','.join(WANT)); a = ap.parse_args(); want = a.params.split(',')
    box = [float(x) for x in a.box.split(',')]; now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    run, res = (dt.datetime.fromisoformat(a.run.replace('Z', '')), a.res) if a.run else data.choose(now)   # live.py check decides the run
    if a.res and not a.run: res = a.res   # an explicit --res is kept also when the run is chosen here (platform5: Eurasia on 0.25°)
    steps = [s for s in ifs.all_steps(run) if s <= a.maxstep and s % a.every == 0]; t0 = time.time()   # the world films: 6-hourly to 7 days
    def index(s):   # the open-data server sometimes drops a connection: retry, never skip a step silently
        for k in range(6):
            try: return ifs._index(run, s, res)
            except Exception as ex: last = ex; time.sleep(10 * (k + 1))
        raise last
    idx = dict(zip(steps, ThreadPoolExecutor(4).map(index, steps)))
    have = sorted(idx[steps[1]]); print('run', run, res, '· the fields at step', steps[1], ':', ' '.join(have), flush=True)
    jobs = [(i, s, p, idx[s][p]) for i, s in enumerate(steps) for p in want if p in idx[s]]
    F = {}; lat = lon = None

    def one(j):
        i, s, p, e = j
        for k in range(4):
            try: return i, p, decode(ifs._field(run, s, res, e), box)
            except Exception as ex: last = ex; time.sleep(10 * (k + 1))
        raise last
    for i, p, (la, lo, v) in ThreadPoolExecutor(8).map(one, jobs):
        if p not in F: F[p] = np.full((len(steps),) + v.shape, np.nan, np.float32); lat, lon = la, lo
        F[p][i] = v
    pl_from = None
    miss = [p for p in want if '@' in p and p not in F]
    if miss and res == '0p1':   # the 0.1° files carry no pressure levels: the same run's 0.25° levels, bilinear onto this grid (recorded)
        try:
            idx2 = dict(zip(steps, ThreadPoolExecutor(4).map(lambda s_: ifs._index(run, s_, '0p25'), steps)))
            jobs2 = [(i, s_, p, idx2[s_][p]) for i, s_ in enumerate(steps) for p in miss if p in idx2[s_]]
            def one2(j):
                i, s_, p, e = j
                for k in range(4):
                    try: return i, p, decode(ifs._field(run, s_, '0p25', e), box)
                    except Exception as ex: last = ex; time.sleep(10 * (k + 1))
                raise last
            for i, p, (la2, lo2, v2) in ThreadPoolExecutor(8).map(one2, jobs2):
                if p not in F: F[p] = np.full((len(steps), len(lat), len(lon)), np.nan, np.float32)
                ia = np.interp(lat, la2, np.arange(len(la2))) if la2[0] < la2[-1] else len(la2) - 1 - np.interp(lat, la2[::-1], np.arange(len(la2)))
                ja = np.interp(lon, lo2, np.arange(len(lo2))); i0 = np.clip(ia.astype(int), 0, len(la2) - 2); j0 = np.clip(ja.astype(int), 0, len(lo2) - 2)
                di, dj = (ia - i0)[:, None], (ja - j0)[None, :]
                F[p][i] = v2[i0][:, j0] * (1 - di) * (1 - dj) + v2[i0][:, j0 + 1] * (1 - di) * dj + v2[i0 + 1][:, j0] * di * (1 - dj) + v2[i0 + 1][:, j0 + 1] * di * dj
            pl_from = '0p25'; have = sorted(set(have) | set(p for p in miss if p in F)); print('pressure levels from 0.25°:', ' '.join(p for p in miss if p in F), flush=True)
        except Exception as ex: print('pressure levels not available:', repr(ex)[:160], flush=True)
    if 'tcc' in F and np.nanmax(F['tcc']) <= 1.01: F['tcc'] *= 100   # a fraction in some files: always % here
    np.savez_compressed(a.out, run=f'{run:%Y-%m-%dT%H:%MZ}', res=res, source=ifs.SOURCE.get((run, res), ifs.BASE), steps=np.array(steps), lat=lat, lon=lon, params=np.array(have), pl_res=str(pl_from or res), made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}',
                        **{p: F.get(p, np.full((len(steps), len(lat), len(lon)), np.nan, np.float32)) for p in want})
    print(f'saved {a.out}: {len(steps)} steps, grid {len(lat)}×{len(lon)}, {time.time() - t0:.0f} s', flush=True)


if __name__ == '__main__':
    main()
