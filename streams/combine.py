"""python3 streams/combine.py WIND_DIR PRECIP_DIR CLOUDS_DIR TEMP_DIR OUT.json — the four streams → hourly point forecasts (Tashkent time, 168 h
from today's local midnight) with the same field names that Open-Meteo's hourly forecast had, so the videos and the bot read them unchanged."""
import json, math, pathlib, sys, datetime as dt
import numpy as np

LEV = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200]
TZ = 5


def load(d):
    p = pathlib.Path(d) / 'data.json'
    return json.loads(p.read_text()) if p.exists() else None


def _one(B, pid, key, h, cum):
    v = B['data'][pid].get(key)
    if v is None: return np.full(len(h), np.nan)
    t0 = dt.datetime.fromisoformat(B['run'].rstrip('Z')).replace(tzinfo=dt.timezone.utc).timestamp() / 3600
    x = np.array([t0 + s for s in B['steps']]); y = np.array([np.nan if a is None else a for a in v], float)
    ok = np.isfinite(y); x, y = x[ok], y[ok]
    if len(x) < 2: return np.full(len(h), np.nan)
    if cum: return np.diff(np.interp(np.append(h, h[-1] + 1), x, y, left=np.nan, right=np.nan))  # an accumulation → the amount of each hour
    return np.interp(h, x, y, left=np.nan, right=np.nan)


def series(S, pid, key, h, cum=False):
    """The stream's values at the hours `h` (linear in time): block A (the newest run), where it has none — block B (the long 00/12 UTC run)."""
    out = _one(S['blocks'][0], pid, key, h, cum)
    for B in S['blocks'][1:]:
        m = ~np.isfinite(out)
        if m.any(): out = np.where(m, _one(B, pid, key, h, cum), out)
    return out


def code(prec, snow, tcc):
    """WMO weather code of an hour from its precipitation (mm), snowfall (water, mm) and the total cloud cover (%)."""
    if prec >= 0.1:
        sn = snow >= 0.5 * prec
        k = 0 if prec < 0.5 else 1 if prec < 2 else 2
        return (71, 73, 75)[k] if sn else (61, 63, 65)[k]
    return 0 if tcc < 20 else 1 if tcc < 45 else 2 if tcc < 80 else 3


def cloud_from_rh(r):
    """Cloud cover of a pressure level from its relative humidity: none under 70 %, full at 95 % (a Sundqvist-type estimate)."""
    return np.clip((r - 70) / 25, 0, 1) * 100


def build(W, P, C, T):
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ)
    t0 = dt.datetime(now.year, now.month, now.day)
    h = dt.datetime.fromisoformat(t0.isoformat()).replace(tzinfo=dt.timezone.utc).timestamp() / 3600 - TZ + np.arange(168)
    out = {'time': [(t0 + dt.timedelta(hours=int(i))).isoformat(timespec='minutes') for i in range(168)]}
    res = {}
    for pid, meta in T['points'].items():
        H = dict(out)
        t2 = series(T, pid, '2t', h) - 273.15; td = series(T, pid, '2d', h) - 273.15
        elev = meta.get('elev'); z = (T['blocks'][0]['data'][pid].get('z') or [None])[0]
        if elev and z is not None:  # a high point: the model's ground (9 km cell) is lower or higher → 6.5 K per km
            dz = elev - z / 9.80665; t2 = t2 - 0.0065 * dz; td = td - 0.0065 * dz
        u = series(W, pid, '10u', h); v = series(W, pid, '10v', h)
        H['temperature_2m'] = t2; H['dew_point_2m'] = td
        H['wind_speed_10m'] = np.hypot(u, v); H['wind_direction_10m'] = (270 - np.degrees(np.arctan2(v, u))) % 360
        H['wind_gusts_10m'] = series(W, pid, '10fg', h); H['pressure_msl'] = series(W, pid, 'msl', h) / 100
        pr = series(P, pid, 'tp', h, cum=True) * 1000; sw = series(P, pid, 'sf', h, cum=True) * 1000
        H['precipitation'] = np.clip(pr, 0, None); H['snowfall'] = np.clip(sw, 0, None) * 0.7  # cm (Open-Meteo's 0.7 cm per mm of water)
        for k, n in (('lcc', 'low'), ('mcc', 'mid'), ('hcc', 'high'), ('tcc', 'total')): H[f'cloud_cover_{n}'] = series(C, pid, k, h) * 100
        for l in LEV:
            H[f'cloud_cover_{l}hPa'] = cloud_from_rh(series(C, pid, f'r@{l}', h))
            H[f'geopotential_height_{l}hPa'] = series(T, pid, f'gh@{l}', h)
        # the freezing level: where the temperature crosses 0 °C going up (m above sea level)
        tl = np.array([series(T, pid, f't@{l}', h) - 273.15 for l in LEV]); zl = np.array([H[f'geopotential_height_{l}hPa'] for l in LEV])
        fz = np.full(168, np.nan)
        for i in range(168):
            for j in range(len(LEV) - 1):
                a, b = tl[j, i], tl[j + 1, i]
                if np.isfinite(a) and np.isfinite(b) and a > 0 >= b and np.isfinite(zl[j, i]) and np.isfinite(zl[j + 1, i]):
                    fz[i] = zl[j, i] + (zl[j + 1, i] - zl[j, i]) * a / (a - b); break
            else:
                if np.isfinite(tl[0, i]) and tl[0, i] <= 0: fz[i] = 0.0
        H['freezing_level_height'] = fz
        tcc = np.nan_to_num(H['cloud_cover_total'], nan=50)
        H['weather_code'] = [code(np.nan_to_num(H['precipitation'][i]), np.nan_to_num(sw[i]), tcc[i]) for i in range(168)]
        res[pid] = {k: (v if k == 'time' else [None if (isinstance(x, float) and not math.isfinite(x)) else (round(float(x), 2) if k != 'weather_code' else int(x)) for x in v]) for k, v in H.items()}
    return res


if __name__ == '__main__':
    W, P, C, T = (load(d) for d in sys.argv[1:5])
    miss = [n for n, s in zip('wind precip clouds temp'.split(), (W, P, C, T)) if s is None]
    if miss: raise SystemExit('streams missing: ' + ','.join(miss))
    runs = {n: s['runs'] for n, s in zip('wpct', (W, P, C, T))}
    res = build(W, P, C, T)
    # the main file stays small (the bot reads it): the 15 places; the Tashkent districts and the world's mountains go to their own files next to it
    out = pathlib.Path(sys.argv[5]); meta = dict(model=T['model'], res=T['blocks'][0]['res'], runs=runs, made=dt.datetime.utcnow().isoformat(timespec='seconds') + 'Z')
    for name, pre in (('points.json', None), ('points_tk.json', 'tk_'), ('points_mtn.json', 'mt_')):
        sel = lambda k: (k.startswith(pre) if pre else not k.startswith(('tk_', 'mt_')))
        (out.parent / name if pre else out).write_text(json.dumps(dict(**meta, where={k: v for k, v in T['points'].items() if sel(k)}, points={k: v for k, v in res.items() if sel(k)}), ensure_ascii=False, separators=(',', ':')))
    print('combined', len(res), 'points', runs)
