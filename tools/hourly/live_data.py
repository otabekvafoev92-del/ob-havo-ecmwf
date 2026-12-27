"""The data of the hourly map «Osmon · по часам» (telegram/live.html, the bot's mini app at /app).

  python3 tools/hourly/live_data.py /tmp/f.npz /tmp/ens.npz OUT

From one ECMWF run:
  temperature, cloud cover and wind — the high-resolution IFS run (the same fields as the films);
  the precipitation CHANCE — the ECMWF ensemble: the share of its members with at least 0.3 mm in the 6-hour window of that hour.
Writes, in the page's own format (unchanged from the page):
  OUT/UZ_live.bin / .json     every hour for 7 days from local midnight today  [hour][P,T,C,W][row][col] uint8, 255 = no data
  OUT/UZ_live15.bin / .json   every 3 hours to 14 days (the page's «m=15»)
  OUT/UZ_geo.json             the regions (names, outlines) for «where am I» and the labels
Nothing is invented: without the ensemble the chance is left empty (255), not guessed from the single run.
"""
import datetime as dt, json, math, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
OFF = 5                                                   # Tashkent, UTC+5
B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
sys.path.insert(0, str(ROOT / 'tools' / 'radar'))
CENTRES = [('tc', 69.2401, 41.2995, 'Toshkent', 'Ташкент'), ('to', 69.3500, 41.0450, 'Nurafshon', 'Нурафшан'), ('si', 68.7842, 40.4897, 'Guliston', 'Гулистан'),
           ('ji', 67.8422, 40.1158, 'Jizzax', 'Джизак'), ('sa', 66.9597, 39.6542, 'Samarqand', 'Самарканд'), ('fe', 71.7864, 40.3864, 'Farg‘ona', 'Фергана'),
           ('na', 71.6726, 40.9983, 'Namangan', 'Наманган'), ('an', 72.3442, 40.7821, 'Andijon', 'Андижан'), ('qa', 65.7900, 38.8606, 'Qarshi', 'Карши'),
           ('su', 67.2783, 37.2242, 'Termiz', 'Термез'), ('bu', 64.4231, 39.7747, 'Buxoro', 'Бухара'), ('nv', 65.3792, 40.1039, 'Navoiy', 'Навои'),
           ('xo', 60.6333, 41.5500, 'Urganch', 'Ургенч'), ('qq', 59.6103, 42.4531, 'Nukus', 'Нукус'), ('xi', 60.3593, 41.3783, 'Xiva', 'Хива'),
           ('sh', 66.8333, 39.0500, 'Shahrisabz', 'Шахрисабз'), ('qo', 70.9428, 40.5286, 'Qo‘qon', 'Коканд'), ('ch', 70.0380, 41.5560, 'Chimyon', 'Чимган')]


def rings(x):
    if not x: return []
    if isinstance(x[0], (int, float)): return []
    if isinstance(x[0], list) and x[0] and isinstance(x[0][0], (int, float)): return [x]
    return [r for y in x for r in rings(y)]


rnd = lambda r: [[round(float(a), 3), round(float(b), 3)] for a, b in r]


def lerp_time(F, st, hrs):
    """fields at the model steps → at the wanted hours (linear in time; outside: the nearest step)"""
    out = np.empty((len(hrs),) + F.shape[1:], np.float32)
    for k, h in enumerate(hrs):
        j = int(np.clip(np.searchsorted(st, h), 1, len(st) - 1)); w = float(np.clip((h - st[j - 1]) / (st[j] - st[j - 1]), 0, 1))
        out[k] = F[j - 1] * (1 - w) + F[j] * w
    return out


def chance(E, run, hrs, LAT, LON):
    """the precipitation chance (%) at the wanted hours on the output grid, from the ensemble's box (0.25°)"""
    if E is None or 'tp_box' not in E.files or E['tp_box'].size == 0 or str(E['run']) != f'{run:%Y-%m-%dT%H:%MZ}': return None
    G = E['tp_box']; st = E['steps'].astype(float); box = E['box']   # G: member, step, lat (north→south), lon
    ok = np.isfinite(G).all(axis=(1, 2, 3)); G = G[ok]
    if len(G) < 40: return None
    A = np.diff(np.concatenate([np.zeros((len(G), 1) + G.shape[2:], np.float32), G], 1), axis=1)    # amount in each 6-hour window
    Pw = 100.0 * (A >= 0.3).mean(0)                                                                   # step, lat, lon
    lo = np.linspace(box[0], box[1], G.shape[3]); la = np.linspace(box[3], box[2], G.shape[2])     # north → south
    out = np.full((len(hrs), len(LAT), len(LON)), np.nan, np.float32)
    fx = np.interp(LON, lo, np.arange(len(lo))); fy = np.interp(LAT, la[::-1], np.arange(len(la))[::-1])
    x0 = np.clip(np.floor(fx).astype(int), 0, len(lo) - 2); y0 = np.clip(np.floor(fy).astype(int), 0, len(la) - 2); ax = fx - x0; ay = fy - y0
    for k, h in enumerate(hrs):
        i = int(np.clip(np.searchsorted(st, h, side='left'), 0, len(st) - 1))                       # the window (st[i]-6, st[i]] holds hour h
        F = Pw[i]
        out[k] = (F[y0][:, x0] * (1 - ay)[:, None] * (1 - ax)[None] + F[y0][:, x0 + 1] * (1 - ay)[:, None] * ax[None]
                  + F[y0 + 1][:, x0] * ay[:, None] * (1 - ax)[None] + F[y0 + 1][:, x0 + 1] * ay[:, None] * ax[None])
    return out, int(ok.sum())


def main():
    f, e, out = sys.argv[1:4]; out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    D = np.load(f); E = np.load(e) if pathlib.Path(e).exists() else None
    run = dt.datetime.strptime(str(D['run']), '%Y-%m-%dT%H:%MZ'); st = D['steps'].astype(float)
    LAT, LON = D['lat'].astype(float), D['lon'].astype(float)
    uz = rings(B['uz']); a_ = np.concatenate([np.array(r) for r in uz])
    lo0, lo1, la0, la1 = a_[:, 0].min() - 0.75, a_[:, 0].max() + 0.75, a_[:, 1].min() - 0.75, a_[:, 1].max() + 0.75
    cols = np.flatnonzero((LON >= lo0) & (LON <= lo1)); rows = np.flatnonzero((LAT >= la0) & (LAT <= la1))
    get = lambda k: D[k][:, rows][:, :, cols].astype(np.float32) if k in D.files else None
    T = get('2t'); T = T - 273.15 if np.nanmax(T) > 100 else T
    C = get('tcc'); C = C / 100.0 if C is not None and np.nanmax(C) > 1.5 else C
    U, V = get('10u'), get('10v'); Wd = np.hypot(U, V) if U is not None else None
    local0 = (run + dt.timedelta(hours=OFF)).replace(hour=0, minute=0)              # local midnight of the run's day
    now_l = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=OFF)
    day0 = now_l.replace(hour=0, minute=0, second=0, microsecond=0)                  # local midnight today
    h_from_run = lambda t_local: (t_local - dt.timedelta(hours=OFF) - run).total_seconds() / 3600
    meta_geo = dict(country=[rnd(r) for r in uz],
                    neighbours=[rnd(r) for c, v in B['neighbours'].items() for r in rings(v.get('r', v) if isinstance(v, dict) else v)],
                    admin=[rnd(r) for g in B['regions'] for r in rings(g['r'])],
                    cities=[{'ru': c[4], 'uz': c[3], 'tr': c[3], 'lat': c[2], 'lon': c[1]} for c in CENTRES], main={'uz': 'Ташкент', 'ru': 'Ташкент', 'tr': 'Ташкент'})
    for suffix, times in (('live', [day0 + dt.timedelta(hours=h) for h in range(168)]),
                          ('live15', [day0 + dt.timedelta(hours=h) for h in list(range(0, 144, 3)) + list(range(144, 337, 6))])):
        hrs = np.array([h_from_run(t) for t in times])
        keep = hrs <= st[-1]; times = [t for t, k in zip(times, keep) if k]; hrs = hrs[keep]
        NH = len(hrs)
        sub_st = max(1, int(math.ceil(math.sqrt(len(cols) * len(rows) / (15000 * 48 / max(48, NH))))))
        rs, cs = slice(None, None, sub_st), slice(None, None, sub_st)
        Tt = lerp_time(T, st, hrs)[:, rs, cs]; Ct = lerp_time(C, st, hrs)[:, rs, cs] if C is not None else None; Wt = lerp_time(Wd, st, hrs)[:, rs, cs] if Wd is not None else None
        la_out, lo_out = LAT[rows][rs], LON[cols][cs]
        P = chance(E, run, hrs, la_out, lo_out)
        def enc(F, k, lo=0.0):
            if F is None: return np.full((NH, len(la_out), len(lo_out)), 255, np.uint8)
            v = np.round((F + lo) * k); return np.where(np.isfinite(v), np.clip(v, 0, 254), 255).astype(np.uint8)
        cube = np.stack([enc(np.clip(P[0], 0, 100) if P else None, 2.5), enc(Tt, 2, 60), enc(Ct, 250), enc(Wt, 5)], 1)
        cube.tofile(out / f'UZ_{suffix}.bin')
        meta = {'region': 'UZ', 'run': run.strftime('%Y-%m-%dT%H:00Z'), 'start': times[0].strftime('%Y-%m-%dT%H:00'), 'off': OFF, 'hours': NH,
                **({'times': [t.strftime('%Y-%m-%dT%H:00') for t in times]} if suffix == 'live15' else {}),
                'lon': [float(lo_out[0]), float(lo_out[-1])], 'lat': [float(la_out[0]), float(la_out[-1])], 'nx': len(lo_out), 'ny': len(la_out),
                'vars': ['P', 'T', 'C', 'W'], 'scale': [[2.5, 0], [2, 60], [250, 0], [5, 0]], 'members': P[1] if P else 0,
                'source': 'ECMWF IFS ' + str(D['res']) + (f' + ENS ({P[1]} members)' if P else ''), **meta_geo}
        json.dump(meta, open(out / f'UZ_{suffix}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
        print(suffix, NH, 'hours', len(la_out), 'x', len(lo_out), 'step', sub_st, 'chance' if P else 'no chance', flush=True)
    geo = {'adm1': [{'id': g['id'], 'name': g['name'], 'c': g.get('c'), 'r': [rnd(r) for r in rings(g['r'])]} for g in B['regions'] if rings(g['r'])], 'adm2': []}
    json.dump(geo, open(out / 'UZ_geo.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
