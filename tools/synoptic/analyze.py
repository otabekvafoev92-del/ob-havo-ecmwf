"""OSMON · Atmosfera tahlili — the analysis: every number the film and the post say comes from here (facts.json).

  python3 tools/synoptic/analyze.py DATADIR   (models.json, IFS.npz, AIFS.npz, GFS.npz, ens.npz) → DATADIR/facts.json

Pressure systems (IFS mean-sea-level pressure, 0.5°): local minima / maxima over Eurasia with a real depth against their surroundings, followed
from step to step (nearest centre within ~700 km per 6 h): centre, pressure, movement (direction, km/h), deepening or filling.
Air masses: 850 hPa temperature and the 850 hPa wind over Uzbekistan (temperature advection −V·∇T). Upper air: the 500 hPa wave (departure of
the height from its latitude mean), blocking (Tibaldi–Molteni index on 500 hPa), the jet stream (250 hPa wind). The polar vortex: GFS 10 hPa
zonal-mean zonal wind at 60°N (a major sudden warming = the wind reversing to easterly). Uzbekistan: the 14 centres from each model, the ECMWF
ensemble's 10–90 % range, and how the newest IFS run differs from the run one day earlier. Deterministic models agreeing is NOT a probability."""
import datetime as dt, json, math, pathlib, sys
import numpy as np
from scipy import ndimage as ndi

TZ = dt.timedelta(hours=5)
LAT = np.linspace(90, -90, 361); LON = np.arange(720) * 0.5
R_E = 6371.0


def load(d, m):
    p = d / f'{m}.npz'
    if not p.exists(): return None
    z = np.load(p); return {k: z[k].astype(np.float32) for k in z.files if k not in ('run', 'steps')} | {'run': str(z['run']), 'steps': [int(s) for s in z['steps']]}


def km(la1, lo1, la2, lo2):
    p1, p2 = math.radians(la1), math.radians(la2); dl = math.radians(lo2 - lo1)
    return R_E * math.acos(max(-1, min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl))))


def bearing(la1, lo1, la2, lo2):
    p1, p2 = math.radians(la1), math.radians(la2); dl = math.radians(lo2 - lo1)
    return (math.degrees(math.atan2(math.sin(dl) * math.cos(p2), math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) + 360) % 360


DIR_UZ = ['shimolga', 'shimoli-sharqqa', 'sharqqa', 'janubi-sharqqa', 'janubga', 'janubi-g‘arbga', 'g‘arbga', 'shimoli-g‘arbga']
DIR_RU = ['на север', 'на северо-восток', 'на восток', 'на юго-восток', 'на юг', 'на юго-запад', 'на запад', 'на северо-запад']
FROM_UZ = ['shimoldan', 'shimoli-sharqdan', 'sharqdan', 'janubi-sharqdan', 'janubdan', 'janubi-g‘arbdan', 'g‘arbdan', 'shimoli-g‘arbdan']
FROM_RU = ['с севера', 'с северо-востока', 'с востока', 'с юго-востока', 'с юга', 'с юго-запада', 'с запада', 'с северо-запада']
octant = lambda b: int(((b + 22.5) % 360) // 45)


def systems(msl, steps):
    """centres of lows and highs over 20–72°N, 0–150°E each step, tracked; a centre must stand ≥ 4 hPa below / above its 1000-km surroundings"""
    j0, j1 = int((90 - 72) / 0.5), int((90 - 20) / 0.5); i0, i1 = 0, int(150 / 0.5)
    found = []
    for k in range(len(steps)):
        P = ndi.gaussian_filter(np.nan_to_num(msl[k], nan=1013.0), 1.0)
        mn = ndi.minimum_filter(P, size=17, mode='wrap'); mx = ndi.maximum_filter(P, size=17, mode='wrap'); ring = ndi.uniform_filter(P, size=33, mode='wrap')
        cs = []
        for kind, M, test in (('L', mn, lambda j, i: P[j, i] <= ring[j, i] - 4 and P[j, i] < 1012), ('H', mx, lambda j, i: P[j, i] >= ring[j, i] + 4 and P[j, i] > 1022)):
            jj, ii = np.where(P == M)
            for j, i in zip(jj, ii):
                if j0 <= j <= j1 and i0 <= i <= i1 and test(j, i): cs.append(dict(kind=kind, lat=float(LAT[j]), lon=float(LON[i]), p=round(float(P[j, i]), 1)))
        found.append(cs)
    tracks = []
    for k, cs in enumerate(found):
        for c in cs:
            best = None
            for t in tracks:
                if t['kind'] != c['kind'] or t['last'] != k - 1: continue
                d = km(t['pts'][-1]['lat'], t['pts'][-1]['lon'], c['lat'], c['lon'])
                if d < 700 and (best is None or d < best[0]): best = (d, t)
            if best and not best[1].get('_taken') == k: t = best[1]; t['pts'].append(dict(c, step=steps[k])); t['last'] = k; t['_taken'] = k
            else: tracks.append(dict(kind=c['kind'], pts=[dict(c, step=steps[k])], last=k, _taken=k))
    out = []
    for t in tracks:
        if len(t['pts']) < 4: continue
        a, b = t['pts'][0], t['pts'][-1]; hrs = b['step'] - a['step']; d = km(a['lat'], a['lon'], b['lat'], b['lon'])
        out.append(dict(kind=t['kind'], pts=[dict(step=p['step'], lat=p['lat'], lon=p['lon'], p=p['p']) for p in t['pts']], start=a['step'], end=b['step'],
                        p0=a['p'], p1=b['p'], pmin=min(p['p'] for p in t['pts']), pmax=max(p['p'] for p in t['pts']), km=round(d), kmh=round(d / max(hrs, 1), 1), dir=round(bearing(a['lat'], a['lon'], b['lat'], b['lon'])),
                        near_uz=min(km(p['lat'], p['lon'], 41.3, 64.5) for p in t['pts'])))
    return out


def uz_box(a):   # Uzbekistan's box (37–46°N, 56–73°E) mean
    j0, j1 = int((90 - 46) / 0.5), int((90 - 37) / 0.5) + 1; i0, i1 = int(56 / 0.5), int(73 / 0.5) + 1
    return np.nanmean(a[..., j0:j1, i0:i1], axis=(-2, -1))


def advection(T, U, V):
    """−V·∇T at 850 hPa, K per day, averaged over Uzbekistan's box (positive: warm air brought in)"""
    dy = 0.5 * 111e3; out = []
    for k in range(T.shape[0]):
        t = T[k]; dTdy = np.gradient(t, axis=0) / (-dy); coslat = np.cos(np.radians(LAT))[:, None]
        dTdx = np.gradient(t, axis=1) / (0.5 * 111e3 * np.maximum(coslat, 0.05))
        out.append(float(uz_box(-(U[k] * dTdx + V[k] * dTdy)) * 86400))
    return out


def blocking(z):
    """Tibaldi–Molteni: a longitude is blocked when the 500 hPa height gradient reverses between 40° and 60°N (and is strong to its north);
    the share of blocked longitudes 30–90°E (the sector upstream of Central Asia)"""
    j = lambda la: int((90 - la) / 0.5); res = []
    for k in range(z.shape[0]):
        Z = z[k] * 10; n = 0; tot = 0
        for i in range(int(30 / 0.5), int(90 / 0.5) + 1, 2):
            tot += 1
            if any((Z[j(60 + d), i] - Z[j(40 + d), i]) / 20 > 0 and (Z[j(80 + d), i] - Z[j(60 + d), i]) / 20 < -10 for d in (-4, 0, 4)): n += 1
        res.append(round(n / tot, 2))
    return res


def main():
    d = pathlib.Path(sys.argv[1]); M = json.load(open(d / 'models.json')); C = [c[0] for c in M['centres']]
    I = load(d, 'IFS'); A = load(d, 'AIFS'); G = load(d, 'GFS')
    for nm, X in (('IFS', I), ('AIFS', A), ('GFS', G)):
        if X: print(nm, X['run'], {k: int(np.isfinite(v).reshape(v.shape[0], -1).any(1).sum()) for k, v in X.items() if isinstance(v, np.ndarray)}, flush=True)   # steps that came, per field
    if I is None: raise SystemExit('no IFS run: no analysis (nothing is invented)')
    steps = I['steps']; run = dt.datetime.fromisoformat(I['run'].replace('Z', ''))
    F = dict(run=I['run'], steps=steps, made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}', used=[m['model'] for m in M['models'] if m['ok'] and m['model'] != 'IFS_prev'],
             missing=[dict(model=m['model'], why=m.get('why')) for m in M['models'] if not m['ok']], runs={m['model']: m['run'] for m in M['models'] if m['ok']})
    # ---- pressure systems ----
    T = systems(I['msl'], steps)
    # one system, one track: a track that runs within 500 km of a longer one of the same kind at the same steps is the same centre
    T.sort(key=lambda t: -len(t['pts'])); keep = []
    for t in T:
        dup = False
        for u in keep:
            if u['kind'] != t['kind']: continue
            us = {p['step']: p for p in u['pts']}; common = [p for p in t['pts'] if p['step'] in us]
            if common and sum(km(p['lat'], p['lon'], us[p['step']]['lat'], us[p['step']]['lon']) < 500 for p in common) >= 0.6 * len(common): dup = True; break
        if not dup: keep.append(t)
    T = keep
    T.sort(key=lambda t: (t['near_uz'], -abs(t['p0'] - 1013)))
    F['systems'] = T
    rel = []
    for t in T:   # the same system split in two tracks is described once
        if t['near_uz'] >= 1800: continue
        mlat = np.mean([p['lat'] for p in t['pts']]); mlon = np.mean([p['lon'] for p in t['pts']])
        if any(r['kind'] == t['kind'] and km(mlat, mlon, np.mean([p['lat'] for p in r['pts']]), np.mean([p['lon'] for p in r['pts']])) < 900 for r in rel): continue
        rel.append(t)
    F['systems_uz'] = rel[:4]
    # ---- air masses over Uzbekistan ----
    t850 = uz_box(I['t850']); adv = advection(I['t850'], I['u850'], I['v850']); u8, v8 = uz_box(I['u850']), uz_box(I['v850'])
    F['t850_uz'] = [round(float(x), 1) for x in t850]; F['adv_uz'] = [round(x, 1) for x in adv]
    F['wind850_from'] = [round((math.degrees(math.atan2(-u, -v)) + 360) % 360) for u, v in zip(u8, v8)]
    kmin = int(np.argmin(t850)); kmax = int(np.argmax(t850))
    F['cold850'] = dict(step=steps[kmin], t=round(float(t850[kmin]), 1), from_deg=F['wind850_from'][kmin]); F['warm850'] = dict(step=steps[kmax], t=round(float(t850[kmax]), 1))
    F['t850_change'] = round(float(t850[-1] - t850[0]), 1)
    # ---- upper air ----
    zz = I['z500']; zan = zz - np.nanmean(zz, axis=2, keepdims=True)
    j0, j1, i0, i1 = int((90 - 50) / 0.5), int((90 - 35) / 0.5), int(55 / 0.5), int(80 / 0.5)
    F['z500_wave_ca'] = [round(float(np.nanmean(zan[k, j0:j1, i0:i1])), 1) for k in range(len(steps))]   # dam: <0 a trough over Central Asia, >0 a ridge
    F['blocking_30_90E'] = blocking(zz)
    w250 = np.hypot(I['u250'], I['v250']); jj0, jj1, ii0, ii1 = int((90 - 55) / 0.5), int((90 - 25) / 0.5), int(40 / 0.5), int(90 / 0.5)
    sub = w250[:, jj0:jj1, ii0:ii1]; F['jet_ca'] = []
    for k, s in enumerate(steps):
        if not np.isfinite(sub[k]).any(): F['jet_ca'].append(dict(step=s, max=None, lat=None)); continue   # a step that did not come: no value
        F['jet_ca'].append(dict(step=s, max=round(float(np.nanmax(sub[k])), 0), lat=float(LAT[jj0 + np.unravel_index(np.nanargmax(sub[k]), sub[k].shape)[0]])))
    if G is not None and 'u10hpa' in G:
        u60 = [round(float(np.nanmean(G['u10hpa'][k, int(30 / 0.5)])), 1) for k in range(len(G['steps']))]
        F['vortex'] = dict(model='GFS', run=G['run'], u60_10hpa=u60, reversal=any(x < 0 for x in u60), min=min(u60), start=u60[0], end=u60[-1])
    # ---- Uzbekistan: centres per model, per local day (from the 6-hourly values: a day's values at 05, 11, 17, 23 local) ----
    days = sorted({(run + dt.timedelta(hours=s) + TZ).date() for s in steps})
    def per_day(series):
        out = {}
        for s, v in zip(steps, series):
            if v is None: continue
            out.setdefault(str((run + dt.timedelta(hours=s) + TZ).date()), []).append(v)
        return out
    P = {m['model']: m['points'] for m in M['models'] if m['ok']}
    cen = {}
    for ci, name in enumerate(C):
        row = {}
        for mod in ('IFS', 'AIFS', 'GFS', 'IFS_prev'):
            if mod not in P or 't2' not in P[mod]: continue
            ser = [x[ci] if x else None for x in P[mod]['t2']]
            if mod == 'IFS_prev': ser = ser[4:] + [None] * 4   # the run one day earlier: its step + 24 h is today's step (the same moment)
            pd_ = per_day(ser); row[mod] = {k: dict(lo=round(min(v), 1), hi=round(max(v), 1), n=len(v)) for k, v in pd_.items() if len(v) >= 4}
            if 'tp' in P[mod]:
                tp = [x[ci] if x else None for x in P[mod]['tp']]
                if mod == 'IFS_prev': tp = tp[4:] + [None] * 4
                daily = {}
                for i in range(1, len(steps)):
                    if tp[i] is None or tp[i - 1] is None: continue
                    k = str((run + dt.timedelta(hours=steps[i] - 3) + TZ).date()); daily[k] = daily.get(k, 0) + max(0.0, tp[i] - tp[i - 1])
                for k in row[mod]:
                    if k in daily: row[mod][k]['mm'] = round(daily[k], 1)
            if mod == 'IFS' and 'sf' in P[mod]:   # the model's own snowfall (water equivalent) per local day: the precipitation phase
                sf = [x[ci] if x else None for x in P[mod]['sf']]; sd = {}
                for i in range(1, len(steps)):
                    if sf[i] is None or sf[i - 1] is None: continue
                    k = str((run + dt.timedelta(hours=steps[i] - 3) + TZ).date()); sd[k] = sd.get(k, 0) + max(0.0, sf[i] - sf[i - 1])
                for k in row[mod]:
                    if k in sd: row[mod][k]['sn'] = round(sd[k], 1)
            if mod == 'IFS' and 'tcc' in P[mod]:   # the mean total cloud cover of the day, %
                cl = per_day([x[ci] if x else None for x in P[mod]['tcc']])
                for k in row[mod]:
                    if k in cl: row[mod][k]['cl'] = round(float(np.mean(cl[k])))
        cen[name] = row
    F['centres'] = cen
    # the ensemble
    ep = d / 'ens.npz'
    if ep.exists():
        E = np.load(ep); names = [str(n) for n in E['names']]; es = [int(s) for s in E['steps']]
        print('ens names', names[:5], 'members', int(E['members']), 'files', E.files, flush=True)
        if int(E['members']) >= 40:
            ens = {}
            for ci, name in enumerate(C):
                if name not in names: continue
                pi = names.index(name); t2m = E['t2'][:, :, pi]; tp = E['tp'][:, :, pi]
                # the 6-h max/min where the open files have them (from 150 h); before that the 6-hourly 2 m temperature itself (a day's range then is approximate)
                mx = np.where(np.isfinite(E['x_mx2t6'][:, :, pi]), E['x_mx2t6'][:, :, pi], t2m) if 'x_mx2t6' in E.files else t2m
                mn = np.where(np.isfinite(E['x_mn2t6'][:, :, pi]), E['x_mn2t6'][:, :, pi], t2m) if 'x_mn2t6' in E.files else t2m
                byd = {}
                for k, s in enumerate(es):
                    dd = str((run + dt.timedelta(hours=s - 3) + TZ).date()); byd.setdefault(dd, []).append(k)
                row = {}
                for dd, ks in byd.items():
                    if len(ks) < 4: continue
                    good = np.isfinite(mx[:, ks]).all(axis=1) & np.isfinite(mn[:, ks]).all(axis=1)   # members with all four 6-h windows of the day
                    if good.sum() < 40: continue                                                     # an incomplete day: not shown
                    hi = np.max(mx[good][:, ks], axis=1); lo = np.min(mn[good][:, ks], axis=1); k0 = ks[0]
                    pr = (tp[:, ks[-1]] - (tp[:, k0 - 1] if k0 > 0 else 0))[good]
                    q = lambda a: [round(float(np.nanpercentile(a, x)), 1) for x in (10, 50, 90)]
                    row[dd] = dict(hi=q(hi), lo=q(lo), mm=q(pr), pc=round(100 * float(np.nanmean(pr >= 1.0))), n=int(good.sum()))
                ens[name] = row
            F['ens'] = dict(members=int(E['members']), run=str(E['run']), centres=ens)
    # ---- agreement and change (Tashkent) ----
    tk = cen.get('Toshkent', {}); agree = []
    for dd in sorted(tk.get('IFS', {})):
        his = [tk[m][dd]['hi'] for m in ('IFS', 'AIFS', 'GFS') if m in tk and dd in tk[m]]
        if len(his) >= 2: agree.append(dict(day=dd, spread=round(max(his) - min(his), 1), models=len(his)))
    F['agreement_tashkent'] = agree
    chg = [dict(day=dd, d=round(tk['IFS'][dd]['hi'] - tk['IFS_prev'][dd]['hi'], 1)) for dd in sorted(tk.get('IFS', {})) if 'IFS_prev' in tk and dd in tk['IFS_prev']]
    F['change_tashkent'] = chg
    # ---- the week's verdicts (Uzbekistan) ----
    if 'ens' in F and F['ens']['centres'] and any(F['ens']['centres'].values()):
        allc = F['ens']['centres']
        # the 7 local days from today (Asia/Tashkent) that the deterministic run covers whole (its 6-hourly values: 4 a day)
        ifs_days = [dd for dd in sorted(F['centres']['Toshkent']['IFS']) if F['centres']['Toshkent']['IFS'][dd]['n'] >= 4][:7]
        print('ensemble days', {c: sorted(v)[:3] + ['…', len(v)] for c, v in list(allc.items())[:2]}, 'IFS days', ifs_days, flush=True)
        def hi_(c, dd): return allc[c][dd]['hi'][1] if dd in allc.get(c, {}) else F['centres'][c]['IFS'].get(dd, {}).get('hi')
        def lo_(c, dd): return allc[c][dd]['lo'][1] if dd in allc.get(c, {}) else F['centres'][c]['IFS'].get(dd, {}).get('lo')
        dds = ifs_days
        meanhi = {dd: float(np.mean([v for v in (hi_(c, dd) for c in C) if v is not None])) for dd in dds}
        meanlo = {dd: float(np.mean([v for v in (lo_(c, dd) for c in C) if v is not None])) for dd in dds}
        F['week'] = dict(days=dds, mean_hi=meanhi, mean_lo=meanlo, coldest=min(meanlo, key=meanlo.get), warmest=max(meanhi, key=meanhi.get),
                         wet=[dict(day=dd, places=[c for c in allc if dd in allc[c] and allc[c][dd]['pc'] >= 50]) for dd in dds],
                         ens_days=[dd for dd in dds if all(dd in allc.get(c, {}) for c in C)])
        # the extremes with their place, straight from the arrays (checked, never written by hand)
        lows = [(lo_(c, dd), c, dd) for c in C for dd in dds if lo_(c, dd) is not None]; highs = [(hi_(c, dd), c, dd) for c in C for dd in dds if hi_(c, dd) is not None]
        F['week']['coldest_place'] = dict(zip(('t', 'place', 'day'), min(lows))); F['week']['warmest_place'] = dict(zip(('t', 'place', 'day'), max(highs)))
        F['week']['tk'] = [dict(day=dd, hi=hi_('Toshkent', dd), lo=lo_('Toshkent', dd)) for dd in dds]
        IF = lambda c, dd, k: F['centres'][c]['IFS'].get(dd, {}).get(k)
        F['week']['precip'] = [dict(day=dd, places=[dict(place=c, mm=IF(c, dd, 'mm'), sn=IF(c, dd, 'sn'), pc=allc.get(c, {}).get(dd, {}).get('pc')) for c in C if (IF(c, dd, 'mm') or 0) >= 1.0]) for dd in dds]
        F['week']['cloud'] = [dict(day=dd, uz=round(float(np.mean([IF(c, dd, 'cl') for c in C if IF(c, dd, 'cl') is not None]))) if any(IF(c, dd, 'cl') is not None for c in C) else None) for dd in dds]
    json.dump(F, open(d / 'facts.json', 'w'), ensure_ascii=False, indent=1, default=float)
    print('systems', len(T), 'near UZ', len(rel), '· t850 UZ', F['t850_uz'][0], '→', F['t850_uz'][-1], '· vortex', F.get('vortex', {}).get('min'), '· week', F.get('week', {}).get('coldest'), F.get('week', {}).get('warmest'))


if __name__ == '__main__':
    main()
