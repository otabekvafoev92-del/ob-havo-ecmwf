"""Fog in Uzbekistan for the next 24 hours — ONE mixed forecast for every district centre (199):
  • ECMWF IFS ensemble (51 members, via the Open-Meteo ensemble API): in each member and hour the air near the ground is saturated
    (2 m temperature − dew point ≤ 1 °C) and the wind is weak (≤ 3 m/s) → the share of members = the ECMWF fog probability;
  • the deterministic «best model» forecast (Open-Meteo: ECMWF / ICON / GFS): visibility and the weather code (45/48 fog) — the expected visibility.
Mixed probability = 0.6 · ECMWF + 0.4 · (1 if visibility < 1 km or fog code, 0.5 if < 2 km, else 0).
For each district: the main fog episode (hours with probability ≥ 30 %): start, strongest hour, clearing; the expected visibility; the probability.
Usage: python tools/fog_mix.py out [keep_video_json]  →  out/fog.json (the bot reads it; the old fields frm/to/vis stay)"""
import sys, json, time, pathlib, datetime as dt, requests
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
G = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; A2 = G['adm2']
TZ = dt.timezone(dt.timedelta(hours=5)); now = dt.datetime.now(TZ).replace(minute=0, second=0, microsecond=0)
H = [now + dt.timedelta(hours=k) for k in range(25)]; HS = [h.strftime('%Y-%m-%dT%H:00') for h in H]


def get(url, params, tries=8):
    for t in range(tries):
        try:
            r = requests.get(url, params=params, timeout=180)
            if r.status_code == 200: return r.json()
            print('http', r.status_code, r.text[:200], flush=True)
            if r.status_code == 400: raise SystemExit(1)
        except requests.RequestException as e: print('net', e, flush=True)
        time.sleep(40 * (t + 1))
    raise SystemExit('no data')


def series(j, key):
    """hour → value for HS (missing → nan)"""
    h = j['hourly']; idx = {t: i for i, t in enumerate(h['time'])}
    return np.array([np.nan if (t not in idx or h[key][idx[t]] is None) else float(h[key][idx[t]]) for t in HS])


pe, vis, code = [], [], []
for i in range(0, len(A2), 40):
    ch = A2[i:i + 40]; lat = ','.join(f"{d['c'][1]:.3f}" for d in ch); lon = ','.join(f"{d['c'][0]:.3f}" for d in ch)
    E = get('https://ensemble-api.open-meteo.com/v1/ensemble', dict(latitude=lat, longitude=lon, models='ecmwf_ifs025', hourly='temperature_2m,dew_point_2m,wind_speed_10m',
                                                                     wind_speed_unit='ms', forecast_days=3, timezone='Asia/Tashkent'))
    E = E if isinstance(E, list) else [E]; time.sleep(4)
    D = get('https://api.open-meteo.com/v1/forecast', dict(latitude=lat, longitude=lon, hourly='visibility,weather_code', forecast_days=3, timezone='Asia/Tashkent'))
    D = D if isinstance(D, list) else [D]; time.sleep(4)
    for e, d in zip(E, D):
        ks = sorted(k for k in e['hourly'] if k.startswith('temperature_2m')); fog = []
        for k in ks:
            sfx = k[len('temperature_2m'):]
            t, td, w = series(e, k), series(e, 'dew_point_2m' + sfx), series(e, 'wind_speed_10m' + sfx)
            m = (t - td <= 1.0) & (w <= 3.0); m = np.where(np.isnan(t) | np.isnan(td) | np.isnan(w), np.nan, m.astype(float)); fog.append(m)
        F = np.array(fog); pe.append(np.nanmean(F, axis=0) if np.isfinite(F).any() else np.full(len(HS), np.nan))   # ECMWF members are 3-hourly: the gaps are filled below
        vis.append(series(d, 'visibility')); code.append(series(d, 'weather_code'))
    print('points', i + len(ch), flush=True)


def fill(a):
    a = a.copy(); x = np.arange(len(a)); ok = np.isfinite(a)
    return np.interp(x, x[ok], a[ok]) if ok.sum() >= 2 else np.nan_to_num(a)


regs = {}; allp = []
for d, p_e, v, c in zip(A2, pe, vis, code):
    p_e = np.clip(fill(p_e), 0, 1); det = np.where((v < 1000) | np.isin(c, (45, 48)), 1.0, np.where(v < 2000, 0.5, 0.0)); det = np.where(np.isnan(v) & np.isnan(c), 0, det)
    p = np.clip(0.6 * p_e + 0.4 * det, 0, 1); allp.append(p)
    on = p >= 0.30
    if not on.any(): continue
    # the main episode: the run of fog hours holding the highest probability (a second, separate night is not glued to it)
    runs, k = [], 0
    while k < len(on):
        if on[k]:
            j = k
            while j + 1 < len(on) and on[j + 1]: j += 1
            runs.append((k, j)); k = j + 1
        else: k += 1
    a, b = max(runs, key=lambda r: p[r[0]:r[1] + 1].max()); pk = a + int(np.argmax(p[a:b + 1])); end = min(b + 1, len(HS) - 1)
    vv = v[a:b + 1]; vmin = float(np.nanmin(vv)) if np.isfinite(vv).any() else None
    pmax = float(p[a:b + 1].max()); est = vmin if (vmin is not None and vmin < 2000) else (300.0 if pmax >= 0.7 else 600.0 if pmax >= 0.5 else 900.0)
    regs.setdefault(d['p'], []).append(dict(ru=d['name']['ru'], uz=d['name']['uz'], lat=d['c'][1], lon=d['c'][0], prob=round(pmax * 100), p_ecmwf=round(float(p_e[a:b + 1].max()) * 100),
                                            frm=HS[a], peak=HS[pk], to=HS[end], vis=round(est / 50) * 50, vis_model=vmin is not None and vmin < 2000, hours=b - a + 1,
                                            more=len(runs) > 1))
R = [dict(ru=G['adm1'][p]['name']['ru'], uz=G['adm1'][p]['name']['uz'], districts=sorted(v, key=lambda x: (-x['prob'], x['frm']))) for p, v in sorted(regs.items())]
P = np.array(allp); share = (P >= 0.30).mean(axis=0)  # the share of districts in fog, hour by hour
json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), start=HS[0], method='mix-ecmwf-ens+best', hours=HS, share=[round(float(x), 3) for x in share], regions=R),
          open(out / 'fog.json', 'w'), ensure_ascii=False)
print('fog districts', sum(len(r['districts']) for r in R), 'peak share', round(float(share.max()), 2), 'at', HS[int(share.argmax())], flush=True)
