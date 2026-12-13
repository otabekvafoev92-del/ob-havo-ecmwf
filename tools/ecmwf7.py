"""ECMWF IFS HRES (open data, 0.25°, the whole world) for the 7-day radar: precipitation, cloud cover, 2 m temperature, sea-level pressure
and the precipitation type, 0–144 h every 3 h and 150–168 h every 6 h (that is all ECMWF publishes for those hours).

Only the needed GRIB messages are downloaded (byte ranges from the .index files). Checks before saving (docs/radar7-prompt.md):
the run is not older than 18 h, every step is present, tp never decreases, no NaN, 5 control cities read back from the GRIB to 0.1 mm.

Usage: python tools/ecmwf7.py OUTDIR   → OUTDIR/e7p.npz (precipitation, in the prob.npz form), OUTDIR/e7w.npz (T, C, P, Y in the wx.npz form), OUTDIR/e7.json
"""
import sys, json, pathlib, datetime as dt, concurrent.futures as cf
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'prob'))
import fetch as F  # get (mirrors, retries), decode (GRIB → values)

GRID = dict(lon0=-180.0, lat0=90.0, d=0.25, W=1440, H=721)
STEPS = list(range(0, 145, 3)) + list(range(150, 169, 6))
PARAMS = ('tp', 'tcc', '2t', 'msl', 'ptype', '10u', '10v', 'mucape')
CTRL = [('Tashkent', 41.25, 69.25), ('London', 51.5, 0.0), ('New York', 40.75, -74.0), ('Tokyo', 35.75, 139.75), ('Moscow', 55.75, 37.5)]


def latest_run(now):
    for k in range(0, 6):
        r = (now - dt.timedelta(hours=12 * k)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=0 if r.hour < 12 else 12)
        d, h = r.strftime('%Y%m%d'), r.strftime('%H')
        if F.get(f'{F.ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-168h-oper-fc.index', tries=2): return r
    raise SystemExit('no ECMWF run with 168 h found')


def to_grid(g):
    """GRIB (0…359.75 E, 90…−90 N) → our grid (−180…179.75, 90…−90)"""
    v = np.asarray(g['v'], np.float32).reshape(g['Nj'], g['Ni']) if np.ndim(g['v']) == 1 else np.asarray(g['v'], np.float32)
    j0 = int(round(((-180 - g['lo1']) % 360) / g['di'])) % g['Ni']  # the column of 180°W (first longitude 0, 180 or −180)
    if j0: v = np.roll(v, -j0, axis=1)
    if g['la1'] < 0: v = v[::-1]
    return v


def step_fields(run, s):
    d, h = run.strftime('%Y%m%d'), run.strftime('%H'); base = f'{F.ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-{s}h-oper-fc'
    idx = F.get(base + '.index')
    if not idx: return s, {}
    out = {}
    for line in idx.decode().strip().split('\n'):
        x = json.loads(line); k = x.get('param')
        if k in PARAMS and k not in out:
            buf = F.get(base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1))
            if buf: out[k] = to_grid(F.decode(buf))
    return s, out


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc); run = latest_run(now)
    age = (now - run).total_seconds() / 3600; print('run', run, f'age {age:.1f} h', flush=True)
    H, W = GRID['H'], GRID['W']; n = len(STEPS)
    TP = np.full((n, H, W), np.nan, np.float32); T = np.full((n, H, W), np.nan, np.float16); C = T.copy(); U = T.copy(); V = T.copy(); K = T.copy(); P = np.full((n, H, W), np.nan, np.float32); Y = np.zeros((n, H, W), np.uint8)
    got = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for s, f in ex.map(lambda s: step_fields(run, s), STEPS):
            i = STEPS.index(s); got[s] = sorted(f)
            if 'tp' in f: TP[i] = f['tp'] * 1000.0  # m → mm, accumulated from the start
            if '2t' in f: T[i] = f['2t'] - 273.15
            if 'tcc' in f: C[i] = f['tcc'] * (100 if np.nanmax(f['tcc']) <= 1.5 else 1)
            if 'msl' in f: P[i] = f['msl'] / 100
            if '10u' in f: U[i] = f['10u']
            if '10v' in f: V[i] = f['10v']
            if 'mucape' in f: K[i] = np.clip(f['mucape'], 0, 60000)
            if 'ptype' in f: Y[i] = np.nan_to_num(f['ptype'], nan=0).astype(np.uint8)
    if 0 in got and 'tp' not in got[0]: TP[0] = 0.0  # step 0 has no tp in some runs: zero by definition
    # ---- checks ----
    problems = []
    if age > 18: problems.append(f'run too old: {age:.1f} h')
    miss = [s for s in STEPS if not ({'tp', '2t', 'tcc'} <= set(got.get(s, [])) or (s == 0 and {'2t', 'tcc'} <= set(got.get(s, []))))]
    if miss: problems.append(f'missing steps/params: {miss[:10]}')
    if np.isnan(TP).any() or np.isnan(T.astype(np.float32)).any(): problems.append('NaN in tp or 2t')
    dec = np.diff(TP, axis=0); worst = float(np.nanmin(dec)) if dec.size else 0
    if worst < -0.5: problems.append(f'tp decreases by {worst:.2f} mm')  # up to a few tenths: the GRIB packing (then clipped)
    TP = np.maximum.accumulate(np.nan_to_num(TP), axis=0)
    has_y = bool(Y.any()); print('ptype', 'yes' if has_y else 'no', flush=True)
    # control cities: our arrays vs a fresh read of the GRIB at step 72
    s72 = STEPS.index(72); _, f72 = step_fields(run, 72); ctrl = []
    for nm, la, lo in CTRL:
        y = int(round((GRID['lat0'] - la) / GRID['d'])); x = int(round((lo - GRID['lon0']) / GRID['d']))
        a = float(TP[s72, y, x]); b = float(f72['tp'][y, x] * 1000) if 'tp' in f72 else float('nan'); ctrl.append((nm, round(a, 2), round(b, 2)))
        if not abs(a - b) <= 0.1: problems.append(f'control {nm}: {a:.2f} vs {b:.2f}')
    print('control', ctrl, flush=True)
    # ---- precipitation windows in the prob.npz form (amt = 40·ln(1 + mm)) ----
    ends = STEPS[1:]; win = np.diff(STEPS); mm = np.clip(np.diff(TP, axis=0), 0, None)
    amt = np.round(np.log1p(mm) * 40).clip(0, 65000).astype(np.uint16)
    rs = run.strftime('%Y-%m-%dT%H:00:00Z')
    np.savez_compressed(out / 'e7p.npz', run=rs, grid=np.array(GRID, dtype=object), steps=np.array(ends), win=np.array(win), amt=amt)
    np.savez_compressed(out / 'e7w.npz', run=rs, grid=np.array(GRID, dtype=object), steps=np.array(STEPS), T=T, C=C, P=P, U=U, V=V, K=np.nan_to_num(K.astype(np.float32)).astype(np.float16), **({'Y': Y} if has_y else {}))
    meta = dict(run=rs, built=now.strftime('%Y-%m-%dT%H:%M:%SZ'), age_h=round(age, 1), steps=STEPS, ptype=has_y, control=ctrl, problems=problems, source='ECMWF Open Data · IFS HRES 0.25° (CC-BY-4.0)')
    (out / 'e7.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1)); print(json.dumps(meta)[:600], flush=True)
    if problems: print('PROBLEMS:', problems, flush=True); sys.exit(2)


if __name__ == '__main__':
    main()
