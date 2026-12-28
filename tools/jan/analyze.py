"""OSMON · Yanvar prognozi — the decades of January from the models, against the 1991–2020 normals.
  python3 tools/jan/analyze.py DIR → DIR/jan.json
Per decade (1–10, 11–20, 21–31 January):
  · temperature: the departure of the daily mean from the normal ((Tmax + Tmin) / 2, CPC 1991–2020) at the 14 centres — GEFS (35-day
    ensemble mean); in the first decade also the ECMWF ensemble (50 members), the two averaged. The day / night values shown are the
    normals plus that departure (the models' own daily extremes are not in the open ensemble-mean data).
  · precipitation: the model total and its share of the normal
  · the pressure pattern: the decade-mean MSLP (GEFS), the Siberian High's centre and pressure (and its departure where the normal came)
  · the arrows: moist air — a 96-hour back-trajectory from Uzbekistan in the 700 hPa wind of the decade's wettest days; cold air — the
    near-surface outflow of the anticyclone traced forward from its centre (geostrophic wind from the MSLP, turned 25° towards lower pressure)
Nothing is invented: every number is computed here from the arrays."""
import datetime as dt, json, math, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic')); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from render import CENTRES

d = pathlib.Path(sys.argv[1]); D = np.load(d / 'daily.npz'); N = np.load(d / 'normals.npz'); meta = json.load(open(d / 'meta.json'))
days = [dt.date.fromisoformat(x) for x in D['days']]; la, lo = D['lat'].astype(float), D['lon'].astype(float)
f = {k: D[k].astype(np.float32) for k in D.files if k not in ('run', 'days', 'lat', 'lon')}
ENS = np.load(d / 'ens.npz') if (d / 'ens.npz').exists() else None
CFS = json.load(open(d / 'cfs.json')) if (d / 'cfs.json').exists() else None
UZBOX = (55.9, 73.2, 37.1, 45.6)


def at(A, lat_, lon_, LA, LO):
    i = (LA[0] - lat_) / (LA[0] - LA[1]); j = (lon_ - LO[0]) / (LO[1] - LO[0]); i0, j0 = int(i), int(j); fi, fj = i - i0, j - j0
    return A[..., i0, j0] * (1 - fi) * (1 - fj) + A[..., i0 + 1, j0] * fi * (1 - fj) + A[..., i0, j0 + 1] * (1 - fi) * fj + A[..., i0 + 1, j0 + 1] * fi * fj


def inside(lon_, lat_, m=0.0): return UZBOX[0] - m <= lon_ <= UZBOX[1] + m and UZBOX[2] - m <= lat_ <= UZBOX[3] + m


def back(U, V, x, y, hours):
    P = [(x, y)]
    for _ in range(hours):
        x, y = P[-1]
        if not (lo[0] + 1 < x < lo[-1] - 1 and la[-1] + 1 < y < la[0] - 1): break
        u, v = float(at(U, y, x, la, lo)), float(at(V, y, x, la, lo)); P.append((x - u * 3600 / (111e3 * math.cos(math.radians(y))), y - v * 3600 / 111e3))
    return [(round(a, 2), round(b, 2)) for a, b in P]


def outflow(M, x, y, hours=240, sign=1):
    """forward from the anticyclone: the geostrophic wind of the MSLP field (hPa), turned 25° to lower pressure (surface friction)"""
    dy = 111e3 * 0.5; P = [(x, y)]
    gy, gx = np.gradient(M * 100.0)   # rows go south: d/dy = −gy/dy
    for _ in range(hours):
        x, y = P[-1]
        if not (lo[0] + 2 < x < lo[-1] - 2 and la[-1] + 2 < y < la[0] - 2) or (sign > 0 and inside(x, y)): break
        fc = 2 * 7.292e-5 * math.sin(math.radians(y)); rho = 1.25; dx = dy * math.cos(math.radians(y))
        dpdx = float(at(gx, y, x, la, lo)) / dx; dpdy = -float(at(gy, y, x, la, lo)) / dy
        ug, vg = -dpdy / (rho * fc), dpdx / (rho * fc); a = math.radians(25); u = ug * math.cos(a) - vg * math.sin(a); v = ug * math.sin(a) + vg * math.cos(a)
        sp = math.hypot(u, v); k = min(1.0, 12.0 / max(sp, 1e-3)); u, v = u * k, v * k   # the path only (speed capped): where the air goes, not how fast
        P.append((x + sign * u * 3600 / (111e3 * math.cos(math.radians(y))), y + sign * v * 3600 / 111e3))
    return [(round(a, 2), round(b, 2)) for a, b in P]


def ens_decade(a, b):
    if ENS is None: return None
    run = dt.datetime.fromisoformat(str(ENS['run']).replace('Z', '')); st = [int(s) for s in ENS['steps']]; names = [str(x) for x in ENS['names']]
    day = [(run + dt.timedelta(hours=s + 5) - dt.timedelta(hours=1)).date() for s in st]
    jj = [i for i, x in enumerate(day) if x.year == 2027 and x.month == 1 and a <= x.day <= b]
    cover = sorted({day[i] for i in jj}); full = [x for x in cover if sum(1 for i in jj if day[i] == x) == 4]
    if len(full) < 7: return None
    jj = [i for i in jj if day[i] in full]; out = dict(days=[str(full[0]), str(full[-1])], n=len(full), members=int(ENS['members']), t={}, mm={})
    tp = ENS['tp'].astype(np.float32); inc = np.diff(np.concatenate([np.zeros_like(tp[:, :1]), tp], 1), axis=1)
    for nm, _, _ in CENTRES:
        if nm not in names: continue
        p = names.index(nm); t = np.nanmean(ENS['t2'][:, jj, p], 1); r = np.nansum(np.maximum(inc[:, jj, p], 0), 1)
        out['t'][nm] = [round(float(np.nanpercentile(t, q)), 1) for q in (10, 50, 90)]; out['mm'][nm] = [round(float(np.nanpercentile(r, q)), 1) for q in (10, 50, 90)]
    return out


J = dict(gefs_run=str(D['run']), ens_run=str(ENS['run']) if ENS is not None else None, normals=meta.get('normals'), decades=[])
for k, (a, b) in enumerate([(1, 10), (11, 20), (21, 31)]):
    ii = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1 and a <= x.day <= b]
    if not ii: continue
    nd = list(range(a - 1, b)); E = ens_decade(a, b) if k == 0 else None
    R = dict(k=k + 1, first=f'2027-01-{a:02d}', last=f'2027-01-{b:02d}', gefs_days=[str(days[ii[0]]), str(days[ii[-1]])], n_gefs=len(ii), ens=E, places={})
    for nm, lon_, lat_ in CENTRES:
        tg = float(np.mean(at(f['t2'][ii], lat_, lon_, la, lo))); pg = float(np.sum(at(f['tp'][ii], lat_, lon_, la, lo))) * (b - a + 1) / len(ii)
        nhi = float(np.nanmean(at(N['tmax'][nd], lat_, lon_, N['tmax_lat'], N['tmax_lon']))); nlo = float(np.nanmean(at(N['tmin'][nd], lat_, lon_, N['tmin_lat'], N['tmin_lon'])))
        npr = float(np.nansum(at(N['pr'][nd], lat_, lon_, N['pr_lat'], N['pr_lon']))); nmean = (nhi + nlo) / 2
        dts = [tg - nmean]; prs = [pg]
        if E and nm in E['t']: dts.append(E['t'][nm][1] - nmean); prs.append(E['mm'][nm][1] * (b - a + 1) / E['n'])
        dT = float(np.mean(dts))
        R['places'][nm] = dict(d_t=round(dT, 1), d_t_gefs=round(dts[0], 1), d_t_ens=round(dts[1], 1) if len(dts) > 1 else None, n_hi=round(nhi, 1), n_lo=round(nlo, 1),
                               hi=round(nhi + dT, 1), lo=round(nlo + dT, 1), mm=round(float(np.mean(prs)), 1), mm_gefs=round(pg, 1), mm_ens=round(prs[1], 1) if len(prs) > 1 else None,
                               n_mm=round(npr, 1), pct=round(100 * float(np.mean(prs)) / npr) if npr > 0.5 else None)
    P = R['places'].values(); R['uz_d_t'] = round(float(np.mean([p['d_t'] for p in P])), 1); R['uz_pct'] = round(float(np.median([p['pct'] for p in P if p['pct'] is not None])))
    R['uz_d_t_gefs'] = round(float(np.mean([p['d_t_gefs'] for p in P])), 1)
    if E: R['uz_d_t_ens'] = round(float(np.mean([p['d_t_ens'] for p in P if p['d_t_ens'] is not None])), 1)
    warm = max(R['places'].items(), key=lambda kv: kv[1]['d_t']); cold = min(R['places'].items(), key=lambda kv: kv[1]['d_t'])
    R['most_above'] = [warm[0], warm[1]['d_t']]; R['least_above'] = [cold[0], cold[1]['d_t']]
    wetp = max(R['places'].items(), key=lambda kv: kv[1]['mm']); R['wettest'] = [wetp[0], wetp[1]['mm'], wetp[1]['pct']]
    # the pressure pattern
    M = np.mean(f['msl'][ii], 0); s = np.ix_((la <= 65) & (la >= 35), (lo >= 50) & (lo <= 125)); A = M[s]; m = np.unravel_index(np.argmax(A), A.shape)
    hy, hx = float(la[(la <= 65) & (la >= 35)][m[0]]), float(lo[(lo >= 50) & (lo <= 125)][m[1]]); R['high'] = dict(lat=hy, lon=hx, p=round(float(A[m]), 1))
    if 'slp' in N.files:
        LA, LO = N['slp_lat'], N['slp_lon']; NS = N['slp']; nm_ = np.nanmean(NS[nd], 0) if NS.shape[0] >= 31 else NS[0]
        gm = np.array([[float(at(M, y, x, la, lo)) if (la[-1] < y < la[0] and lo[0] <= x < lo[-1]) else np.nan for x in LO] for y in LA]); an = gm - nm_
        bx = lambda Z: float(np.nanmean(Z[np.ix_((LA >= 40) & (LA <= 65), (LO >= 80) & (LO <= 120))]))
        R['siberian_high'] = dict(model=round(bx(gm), 1), normal=round(bx(nm_), 1), d=round(bx(gm) - bx(nm_), 1), normal_src='monthly' if NS.shape[0] < 31 else 'daily')
        R['msl_anom'] = dict(lat=LA.tolist(), lon=LO.tolist(), a=[[None if not np.isfinite(v) else round(float(v), 1) for v in row] for row in an])
        sl = np.ix_((LA >= 25) & (LA <= 50), (LO >= 25) & (LO <= 80)); A2 = an[sl]
        if np.isfinite(A2).any():
            q = np.unravel_index(np.nanargmin(A2), A2.shape); R['low_anom'] = dict(lat=float(LA[(LA >= 25) & (LA <= 50)][q[0]]), lon=float(LO[(LO >= 25) & (LO <= 80)][q[1]]), a=round(float(A2[q]), 1))
    # the arrows
    uzp = np.array([np.mean([float(at(f['tp'][i], y, x, la, lo)) for _, x, y in CENTRES]) for i in ii])
    order = np.argsort(-uzp); wet = [ii[j] for j in order[:max(2, len(ii) // 3)] if uzp[j] >= 0.3]
    R['uz_mm_days'] = [round(float(x), 1) for x in uzp]; R['wet_days'] = [str(days[i]) for i in wet]
    if wet: R['moist_path'] = back(np.mean(f['u700'][wet], 0), np.mean(f['v700'][wet], 0), 65.5, 40.0, 96)
    # the near-surface air over northern Uzbekistan traced back along the anticyclone's outflow (120 h), drawn from its origin to Uzbekistan
    bp = outflow(M, 64.5, 43.0, 120, sign=-1); R['cold_path'] = bp[::-1]
    R['cold_from_high'] = bool(math.hypot((bp[-1][0] - hx) * math.cos(math.radians(hy)), bp[-1][1] - hy) < 22 and bp[-1][1] > 44)
    if CFS and CFS.get('members'):   # the third model (NOAA CFSv2, its 4 members): the same departure and share, against the same normals
        dts, pcs = [], []
        for ci, (nm, lon_, lat_) in enumerate(CENTRES):
            dd_ = [f'2027-01-{q:02d}' for q in range(a, b + 1)]; tm, pm = [], []
            for M_ in CFS['members']:
                ok_ = [x for x in dd_ if x in M_ and M_[x]['t'] and M_[x]['n'] == 4]
                if len(ok_) >= 0.8 * len(dd_): tm.append(np.mean([M_[x]['t'][ci] for x in ok_])); pm.append(np.sum([M_[x]['mm'][ci] for x in ok_]) * len(dd_) / len(ok_))
            if tm:
                Pn = R['places'][nm]; nmean = (Pn['n_hi'] + Pn['n_lo']) / 2; dts.append(float(np.mean(tm)) - nmean)
                if Pn['n_mm'] > 0.5: pcs.append(100 * float(np.mean(pm)) / Pn['n_mm'])
        if dts: R['cfs'] = dict(run=CFS['run'], members=len(CFS['members']), uz_d_t=round(float(np.mean(dts)), 1), uz_pct=round(float(np.median(pcs))) if pcs else None)
    cf_ok = 'cfs' not in R or (abs(R['cfs']['uz_d_t'] - R['uz_d_t']) < 1.5 and (R['cfs']['uz_pct'] is None or (R['cfs']['uz_pct'] >= 100) == (R['uz_pct'] >= 100) or abs(R['cfs']['uz_pct'] - R['uz_pct']) < 30))
    R['cfs_agrees'] = bool(cf_ok)
    R['conf'] = 'high' if k == 0 and E and abs(R['uz_d_t_gefs'] - R['uz_d_t_ens']) < 1.5 else 'medium' if (k == 0 or (k == 1 and cf_ok)) else 'low'
    J['decades'].append(R)
    print(f"D{k + 1}: GEFS {len(ii)} d · UZ ΔT {R['uz_d_t']} (GEFS {R['uz_d_t_gefs']}, ENS {R.get('uz_d_t_ens')}) · precip {R['uz_pct']}% · H {R['high']} · SH {R.get('siberian_high')} "
          f"· L-anom {R.get('low_anom')} · wet {R['wet_days']} · moist from {R.get('moist_path', [None])[-1]} · cold origin {R['cold_path'][0]} from H {R['cold_from_high']} · CFS {R.get('cfs')} agrees {R['cfs_agrees']} · {R['conf']}")
    print('    Toshkent', R['places']['Toshkent'])
# ---- the month day by day (for the animation, the Tashkent chart and the accumulation map) ----
jd = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1]
ensd = {}
if ENS is not None:
    run = dt.datetime.fromisoformat(str(ENS['run']).replace('Z', '')); st = [int(s) for s in ENS['steps']]; names = [str(x) for x in ENS['names']]
    dayl = [(run + dt.timedelta(hours=s + 5) - dt.timedelta(hours=1)).date() for s in st]
    for x in sorted(set(dayl)):
        ii_ = [i for i, y in enumerate(dayl) if y == x]
        if len(ii_) == 4 and 'Toshkent' in names: ensd[str(x)] = float(np.nanmedian(np.nanmean(ENS['t2'][:, ii_, names.index('Toshkent')], 1)))
lonT, latT = next((x, y) for n, x, y in CENTRES if n == 'Toshkent'); M = []
for i in jd:
    x = days[i]; n = x.day - 1
    w7 = list(range(max(0, n - 3), min(31, n + 4)))   # the daily normal smoothed over 7 days (the 30-year mean of single days is noisy)
    nhi = float(np.mean(at(N['tmax'][w7], latT, lonT, N['tmax_lat'], N['tmax_lon']))); nlo = float(np.mean(at(N['tmin'][w7], latT, lonT, N['tmin_lat'], N['tmin_lon'])))
    dg = float(at(f['t2'][i], latT, lonT, la, lo)) - (nhi + nlo) / 2; dts = [dg] + ([ensd[str(x)] - (nhi + nlo) / 2] if str(x) in ensd else []); dT = float(np.mean(dts))
    uzmm = float(np.mean([float(at(f['tp'][i], y, xx, la, lo)) for _, xx, y in CENTRES]))
    from fx import centres   # the Siberian High's centre that day — the same detection the films draw (none over Tibet / Tarim, where SLP is extrapolated)
    cs = [x for x in centres(f['msl'][i], float(la[0]), -0.5, float(lo[0]), 0.5, (45, 120, 38, 66), 'H', depth=3.0) if not (70 <= x[0] <= 106 and x[1] <= 41)]
    M.append(dict(day=str(x), n_hi=round(nhi, 1), n_lo=round(nlo, 1), hi=round(nhi + dT, 1), lo=round(nlo + dT, 1), d_t=round(dT, 1), mm=round(float(at(f['tp'][i], latT, lonT, la, lo)), 1),
                  uz_mm=round(uzmm, 1), sh=round(cs[0][2], 1) if cs else None))
for q in range(len(M)):
    if M[q]['sh'] is None: M[q]['sh'] = M[q - 1]['sh'] if q else next(r['sh'] for r in M if r['sh'] is not None)
J['month'] = M
for R in J['decades']:   # the decade's Siberian High: the mean of the daily centres (the same numbers as the films' daily chart)
    v = [r['sh'] for r in M if int(R['first'][-2:]) <= int(r['day'][-2:]) <= int(R['last'][-2:])]; R['sh_daily_mean'] = round(float(np.mean(v)), 1) if v else None
tot = {}
for nm, x, y in CENTRES:
    mm = float(np.sum([float(at(f['tp'][i], y, x, la, lo)) for i in jd])); nn = float(np.nansum(at(N['pr'][[days[i].day - 1 for i in jd]], y, x, N['pr_lat'], N['pr_lon'])))
    tot[nm] = dict(mm=round(mm, 1), n_mm=round(nn, 1), pct=round(100 * mm / nn) if nn > 0.5 else None)
J['month_totals'] = tot; J['month_days'] = [str(days[jd[0]]), str(days[jd[-1]])]
print('month', J['month_days'], 'Tashkent warmest', max(M, key=lambda r: r['hi']), 'coldest', min(M, key=lambda r: r['lo']))
json.dump(J, open(d / 'jan.json', 'w'), ensure_ascii=False, indent=1, default=float)
