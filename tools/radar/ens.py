"""The ECMWF ensemble (ENS) for the 14-day films (the owner, 27.12.2026: «запусти 52 модели в 14-дневные видео»).

51 forecasts of one run: the high-resolution IFS run the films are drawn from + the 50 ENS members ECMWF publishes openly
(the control member is not in open data).
From ECMWF open data (data.ecmwf.int, enfo/ef and enfo/cf, 0.25°): only the byte ranges of 2 m temperature and total precipitation, every
6 hours to 360 h. Only the values the films and texts use are kept: Tashkent (the chart's point) and the 14 centres.

  python3 tools/radar/ens.py RUN_ISO out.npz
  → npz: run, steps (h), members (count), names, t2 (member, step, point; °C), tp (member, step, point; mm accumulated from the start)

Nothing is invented: a member or a step that did not come is NaN and counted; the films use the ensemble only when ≥ 40 members came.
"""
import datetime as dt, json, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = 'https://data.ecmwf.int/forecasts'
FAST = 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'   # the official mirror (same files): many parallel byte ranges
UA = {'User-Agent': 'OsmonObHavo/1.0'}
TASH = ('tashkent', 69.2401, 41.2995)


def points():
    import os
    if os.environ.get('OSMON_ENS_POINTS'):   # the mini app (branch app2): its own list of places [[id, lon, lat], …]
        return [tuple(x) for x in json.load(open(os.environ['OSMON_ENS_POINTS']))]
    sys.path.insert(0, str(ROOT / 'tools' / 'radar'))
    try:
        import render as RD
        C = [(c[0], c[1], c[2]) for c in RD.CENTRES]
    except Exception:
        C = []
    return [TASH] + [c for c in C if c[0] != 'tashkent']


import threading
_TL = threading.local()
def get(url, headers=None):
    if not hasattr(_TL, 's'): _TL.s = requests.Session()
    for k in range(5):
        try:
            r = _TL.s.get(url if k < 3 else url.replace(FAST, BASE), headers={**UA, **(headers or {})}, timeout=90)
            if r.status_code == 404: return None
            r.raise_for_status(); return r
        except Exception:
            time.sleep(2 + 3 * k)
    return None


BOX = (54.0, 76.0, 35.0, 47.5)   # the Uzbekistan box kept whole (0.25°) for the hourly map's precipitation chance


def decode_points(msg, P):
    """the member number, the values at the points, and the box (0.25° global regular grid, north to south, 0…359.75° east)"""
    import eccodes
    g = eccodes.codes_new_from_message(msg)
    try:
        num = eccodes.codes_get(g, 'number') if eccodes.codes_is_defined(g, 'number') else 0
        ni, nj = eccodes.codes_get(g, 'Ni'), eccodes.codes_get(g, 'Nj'); la1 = eccodes.codes_get(g, 'latitudeOfFirstGridPointInDegrees')
        lo1 = eccodes.codes_get(g, 'longitudeOfFirstGridPointInDegrees'); di = 360.0 / ni; dj = abs(eccodes.codes_get(g, 'jDirectionIncrementInDegrees'))
        V = eccodes.codes_get_values(g).reshape(nj, ni)
    finally: eccodes.codes_release(g)
    ix = lambda lo: int(round(((lo - lo1) % 360) / di)) % ni; jy = lambda la: int(round((la1 - la) / dj))
    out = [float(V[jy(la), ix(lo)]) for _, lo, la in P]
    box = V[jy(BOX[3]):jy(BOX[2]) + 1, ix(BOX[0]):ix(BOX[1]) + 1].astype(np.float32).copy()   # a copy: a view would keep the whole global field in memory
    return int(num), out, box


import os
WANTP = tuple(os.environ.get('OSMON_ENS_PARAMS', '2t,tp').split(','))   # the mini app adds mx2t6, mn2t6 (the 6-hour max / min) when the files have them


def main():
    run = dt.datetime.fromisoformat(sys.argv[1].replace('Z', '')); out = sys.argv[2]
    P = points(); steps = list(range(6, 361, 6)); t0 = time.time()
    day = f'{run:%Y%m%d}'; hh = f'{run:%H}'
    lst = get(f'{BASE}/{day}/{hh}z/ifs/0p25/enfo/')
    if lst is not None:
        import re as _re; print('ens: file kinds at 360 h:', sorted(set(_re.findall(r'360h-enfo-([a-z]+)\.index', lst.text))), flush=True)
    jobs = []
    IDX = dict(zip(steps, ThreadPoolExecutor(16).map(lambda s: get(f'{FAST}/{day}/{hh}z/ifs/0p25/enfo/{day}{hh}0000-{s}h-enfo-ef.index'), steps)))
    for s in steps:
        for kind in ('ef',):   # open data: 50 perturbed members (the control is not published openly)
            idx = IDX[s]
            if idx is None: continue
            for l in idx.text.splitlines():
                try: j = json.loads(l)
                except Exception: continue
                if j.get('param') in WANTP and j.get('type') in ('pf', 'cf'):
                    jobs.append((s, j['param'], f'{FAST}/{day}/{hh}z/ifs/0p25/enfo/{day}{hh}0000-{s}h-enfo-{kind}.grib2', int(j['_offset']), int(j['_length'])))
    print('ens: fields to read', len(jobs), f'{sum(j[4] for j in jobs) / 1e6:.0f} MB', flush=True)
    # fast: the members of one field lie next to each other in the file — one request per run of neighbouring messages, not one per member
    blocks = {}
    for s_, p_, u_, o_, n_ in sorted(jobs, key=lambda j: (j[2], j[3])):
        B = blocks.setdefault(u_, [])
        if B and o_ <= B[-1]['end'] + 4096 and B[-1]['end'] - B[-1]['start'] < 64e6: B[-1]['end'] = max(B[-1]['end'], o_ + n_); B[-1]['msgs'].append((s_, p_, o_, n_))
        else: B.append(dict(start=o_, end=o_ + n_, msgs=[(s_, p_, o_, n_)]))
    reqs = [(u_, b_) for u_, bl in blocks.items() for b_ in bl]
    print('ens: requests', len(reqs), flush=True)
    T = np.full((51, len(steps), len(P)), np.nan, np.float32); R = np.full((51, len(steps), len(P)), np.nan, np.float32)
    X = {q: np.full((51, len(steps), len(P)), np.nan, np.float32) for q in WANTP if q not in ('2t', 'tp')}
    def one(req):
        u_, b_ = req
        r = get(u_, headers={'Range': f'bytes={b_["start"]}-{b_["end"] - 1}'})
        if r is None: return []
        data = r.content; out_ = []
        for s_, p_, o_, n_ in b_['msgs']:
            num, vals, box = decode_points(data[o_ - b_['start']:o_ - b_['start'] + n_], P); out_.append((s_, p_, num, vals, box))
        return out_
    got = 0; GB = None
    for res in ThreadPoolExecutor(64).map(one, reqs):
        for s_, p_, num, vals, box in res:
            i = steps.index(s_)
            if not 0 <= num <= 50: continue
            if p_ == 'tp':
                if GB is None: GB = np.full((51, len(steps)) + box.shape, np.nan, np.float32)
                GB[num, i] = box * 1000.0
            if p_ in X: X[p_][num, i] = np.array(vals, np.float32) - 273.15; got += 1; continue
            (T if p_ == '2t' else R)[num, i] = np.array(vals, np.float32) - (273.15 if p_ == '2t' else 0); got += 1
    R *= 1000.0   # m → mm
    members = int(np.sum(np.isfinite(T[:, -1, 0])))
    np.savez_compressed(out, run=f'{run:%Y-%m-%dT%H:%MZ}', steps=np.array(steps), members=members, names=np.array([p[0] for p in P]), t2=T, tp=R, box=np.array(BOX), tp_box=GB if GB is not None else np.zeros((0,), np.float32),
                        made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}', **{'x_' + q: v for q, v in X.items()})
    print(f'ens: {got} fields, {members} members complete to 360 h, {time.time() - t0:.0f} s → {out}', flush=True)


if __name__ == '__main__':
    main()
