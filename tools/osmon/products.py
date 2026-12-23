"""Osmon · «Погода по районам»: from one IFS extract (data.py) to everything the bot shows, for every place of the directory.

  python products.py data/ifs_points.json directory.json out [--workers 4]
  → out/index.json              run, resolution, made, the regions and their places (ids, names) — the bot's menus
  → out/r<N>.json               per place: the 3-hourly series of the next 6 days (card, 48 h, 72 h, precipitation, wind, fog, snow — the bot writes
                                 the texts itself at the moment of the request, so «now» is always now) and the 14 days
  → out/img/<id>_<kind>_<L>.jpg kinds: a14 (the 14 days, Arctic Blue), mg (the meteogram, Arctic Blue) — ru and uz

Units: °C (2 m, corrected from the model's terrain to the place's height by 6.5 °C/km), m/s, mm, hPa (at sea level), %, cm of snow.
Daily values: the minimum and the maximum of the local day (Tashkent time) from the model's 3 h (to 144 h) / 6 h interval extremes (mn2t/mx2t);
a day is kept only if the model covers all of it — the 14 days are never filled in.
"""
import argparse, datetime as dt, json, pathlib, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
TZ = 5
UTCNOW = lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def arr(d, k): return np.array([np.nan if v is None else v for v in d[k]], dtype=float)


def place(rec, p):
    run = dt.datetime.fromisoformat(rec['run'].replace('Z', '')); steps = rec['steps']; d = p['data']
    elev = p.get('elev'); z = p.get('z'); corr = 0.0065 * (z - elev) if (z is not None and elev is not None) else 0.0
    t = [run + dt.timedelta(hours=s) for s in steps]; loc = [x + dt.timedelta(hours=TZ) for x in t]
    T = arr(d, '2t') - 273.15 + corr; Td = np.minimum(arr(d, '2d') - 273.15 + corr, T)
    u, v = arr(d, '10u'), arr(d, '10v'); Wd = np.hypot(u, v); Dir = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
    G = arr(d, '10fg'); C = arr(d, 'tcc') * 100; LC = arr(d, 'lcc') * 100
    tp = arr(d, 'tp') * 1000; sf = arr(d, 'sf') * 1000
    P = np.concatenate([[0], np.maximum(0, np.diff(np.nan_to_num(tp)))]); S = np.minimum(np.concatenate([[0], np.maximum(0, np.diff(np.nan_to_num(sf)))]), P)
    MSL = arr(d, 'msl') / 100; sd = arr(d, 'sd'); rsn = arr(d, 'rsn'); SD = np.where(np.isfinite(sd) & (sd > 0), sd * 1000 / np.maximum(np.nan_to_num(rsn, nan=250), 50) * 100, 0)
    TX = arr(d, 'mx2t') - 273.15 + corr; TN = arr(d, 'mn2t') - 273.15 + corr; PT = arr(d, 'ptype')
    es = lambda x: 6.112 * np.exp(17.62 * x / (243.12 + x)); RH = np.clip(100 * es(Td) / es(T), 1, 100)
    i3 = [i for i, s in enumerate(steps) if s <= 144]
    r1 = lambda a, i, n=1: None if not np.isfinite(a[i]) else round(float(a[i]), n)
    ii = lambda a, i: int(a[i]) if np.isfinite(a[i]) else None
    ser = dict(t=[loc[i].isoformat(timespec='minutes') for i in i3], T=[r1(T, i) for i in i3], Td=[r1(Td, i) for i in i3], W=[r1(Wd, i) for i in i3],
               D=[ii(Dir, i) for i in i3], G=[r1(G, i) for i in i3], C=[ii(C, i) for i in i3], LC=[ii(LC, i) for i in i3],
               P=[round(float(P[i]), 1) for i in i3], S=[round(float(S[i]), 1) for i in i3], MSL=[r1(MSL, i) for i in i3], RH=[ii(RH, i) for i in i3],
               SD=[round(float(SD[i])) for i in i3], TX=[r1(TX, i) for i in i3], TN=[r1(TN, i) for i in i3], pt=[ii(PT, i) for i in i3])
    # the step 0 has no interval values: the next step's (the bot only reads the values around «now»)
    for k in ('G', 'TX', 'TN'):
        if ser[k] and ser[k][0] is None and len(ser[k]) > 1: ser[k][0] = ser[k][1]
    by = {}
    for i in range(1, len(steps)):
        h = steps[i] - steps[i - 1]; mid = run + dt.timedelta(hours=steps[i] - h / 2 + TZ)
        by.setdefault(mid.date(), []).append((i, h))
    # night (21:00 the day before → 09:00) and day (09:00 → 21:00), local time, by the middle of each model interval (the owner, 23.12.2026)
    nmin, dmax = {}, {}
    for i in range(1, len(steps)):
        h = steps[i] - steps[i - 1]; mid = run + dt.timedelta(hours=steps[i] - h / 2 + TZ)
        if 9 <= mid.hour < 21:
            if np.isfinite(TX[i]): dmax[mid.date()] = max(dmax.get(mid.date(), -999), float(TX[i]))
        else:
            k = mid.date() + dt.timedelta(days=1) if mid.hour >= 21 else mid.date()
            if np.isfinite(TN[i]): nmin.setdefault(k, []).append((steps[i] - h, float(TN[i])))
    first = run + dt.timedelta(hours=steps[0] + TZ)   # a night or a day the run started inside of is not complete: left out (never half a night)
    nmin = {k: min(v for _, v in vv) for k, vv in nmin.items() if dt.datetime.combine(k, dt.time(0)) - dt.timedelta(hours=3) >= first}
    dmax = {k: v for k, v in dmax.items() if dt.datetime.combine(k, dt.time(9)) >= first}
    today = (UTCNOW() + dt.timedelta(hours=TZ)).date(); days = []
    for dd in sorted(by):
        ix = by[dd]; cover = sum(h for _, h in ix)
        if dd < today or (cover < 24 and dd != today): continue   # past days and the last, partly covered day are dropped (never invented)
        I = [i for i, _ in ix]
        tx = [TX[i] for i in I if np.isfinite(TX[i])]; tn = [TN[i] for i in I if np.isfinite(TN[i])]
        if not tx or not tn: continue
        iw = max(I, key=lambda i: Wd[i] if np.isfinite(Wd[i]) else -1)
        pts = [int(PT[i]) for i in I if np.isfinite(PT[i]) and PT[i] > 0 and P[i] >= 0.1]
        gs = [G[i] for i in I if np.isfinite(G[i])]
        days.append(dict(d=dd.isoformat(), tmax=round(max(tx), 1), tmin=round(min(tn), 1), p=round(float(sum(P[i] for i in I)), 1), s=round(float(sum(S[i] for i in I)), 1),
                         w=round(float(Wd[iw]), 1), dir=int(Dir[iw]), g=round(float(max(gs)), 1) if gs else None, c=int(np.nanmean([C[i] for i in I])),
                         pt=max(set(pts), key=pts.count) if pts else None, sd=round(float(SD[I[-1]])), part=cover < 24,
                         tn_n=round(nmin[dd], 1) if dd in nmin else None, tx_d=round(dmax[dd], 1) if dd in dmax and dmax[dd] > -999 else None))
    now = UTCNOW() + dt.timedelta(hours=TZ)
    j0 = min(range(len(i3)), key=lambda k: abs((loc[i3[k]] - now).total_seconds()))
    h72 = {k: v[j0:j0 + 25] for k, v in ser.items()}; mg = {k: v[j0:j0 + 41] for k, v in ser.items()}
    # the professional meteogram: 7 days from now at the model's own steps (3 h, then 6 h), with the three cloud levels when the data have them
    opt = lambda k, f=100: arr(d, k) * f if k in d else np.full(len(steps), np.nan)
    HC, MC = opt('hcc'), opt('mcc'); s0 = steps[i3[j0]]
    iP = [i for i, s in enumerate(steps) if s0 <= s <= s0 + 168]
    pro = dict(t=[loc[i].isoformat(timespec='minutes') for i in iP], h=[steps[i] for i in iP], T=[r1(T, i) for i in iP], Td=[r1(Td, i) for i in iP], W=[r1(Wd, i) for i in iP],
               D=[ii(Dir, i) for i in iP], G=[r1(G, i) for i in iP], C=[ii(C, i) for i in iP], LC=[ii(LC, i) for i in iP], MC=[ii(MC, i) for i in iP], HC=[ii(HC, i) for i in iP],
               P=[round(float(P[i]), 1) for i in iP], S=[round(float(S[i]), 1) for i in iP], MSL=[r1(MSL, i) for i in iP], RH=[ii(RH, i) for i in iP],
               SD=[round(float(SD[i]), 1) if np.isfinite(sd[i]) else None for i in iP], pt=[ii(PT, i) for i in iP])   # a missing snow value stays missing, never 0
    return dict(id=p['id'], name={'ru': p['ru'], 'uz': p['uz']}, centre={'ru': p['centre_ru'], 'uz': p['centre_uz']}, kind=p['kind'], region_id=p['region'],
                lat=p['lat'], lon=p['lon'], elev=p.get('elev'), z=None if z is None else round(z), series=ser, days=days, h72=h72, mg=mg, pro=pro)


def pics(args):
    P, outdir = args
    import render_pro, render_arctic
    from PIL import Image
    done = []
    for L in ('ru', 'uz'):   # the approved designs (23.12.2026): the 14 days and the meteogram in Arctic Blue, photos only
        for kind, f in (('a14', lambda q: render_arctic.still(P, L, q)), ('mg', lambda q: render_pro.meteogram(P, L, q, arctic=True, land=True))):
            png = pathlib.Path(outdir) / 'img' / f"{P['id']}_{kind}_{L}.png"; jpg = png.with_suffix('.jpg')
            try:
                if f(png): Image.open(png).convert('RGB').save(jpg, quality=86, optimize=True, progressive=True); png.unlink(); done.append(jpg.name)
            except Exception as e: print('picture failed', P['id'], kind, L, repr(e)[:200], flush=True)
    return done


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('data'); ap.add_argument('directory'); ap.add_argument('out'); ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--only', default=''); a = ap.parse_args()
    rec = json.load(open(a.data)); D = json.load(open(a.directory)); out = pathlib.Path(a.out); (out / 'img').mkdir(parents=True, exist_ok=True)
    meta = dict(run=rec['run'], res=rec['res'], made=rec['made'], steps_last=rec['steps'][-1])
    places = []
    for p in rec['points']:
        if a.only and p['id'] not in a.only.split(','): continue
        q = place(rec, p); q['meta'] = meta; q['region'] = next(({'ru': r['ru'], 'uz': r['uz']} for r in D['regions'] if r['id'] == p['region']), {'ru': '', 'uz': ''}); places.append(q)
    for r in D['regions']:
        rows = [dict(id=q['id'], name=q['name'], centre=q['centre'], kind=q['kind'], lat=q['lat'], lon=q['lon'], elev=q['elev'], series=q['series'], days=q['days']) for q in places if q['region_id'] == r['id']]
        json.dump(dict(meta=meta, region=r['id'], places=rows), open(out / f"{r['id']}.json", 'w'), ensure_ascii=False, separators=(',', ':'))
    idx = dict(meta=meta, regions=[dict(id=r['id'], ru=r['ru'], uz=r['uz'], places=[dict(id=q['id'], ru=q['name']['ru'], uz=q['name']['uz'], kind=q['kind']) for q in places if q['region_id'] == r['id']]) for r in D['regions']])
    json.dump(idx, open(out / 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    with ProcessPoolExecutor(a.workers) as ex:
        n = sum(len(x) for x in ex.map(pics, [(q, str(out)) for q in places]))
    sz = sum(f.stat().st_size for f in (out / 'img').glob('*.jpg'))
    print(f'places {len(places)} · pictures {n} · {sz / 1e6:.1f} MB · run {meta["run"]} {meta["res"]}', flush=True)
    return 0 if places and n >= len(places) * 3 else 1


if __name__ == '__main__':
    sys.exit(main())
