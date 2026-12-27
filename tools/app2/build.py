"""OSMON WEATHER Mini App 2.0 — the prepared data sets (branch app2, not deployed to the bot).

  python3 tools/app2/build.py F.npz ENS.npz STATIONS.json OUTDIR

From ONE ECMWF IFS run (open data, the grid the run came in: 0.1° when complete, else 0.25°) and the 50 open ENS members of the same run:
  OUTDIR/meta.json        run, times (UTC), regions in the car-plate order, places, mountains, stations, what each field is
  OUTDIR/p/<region>.json  per place: the model series at the NEAREST grid node (no interpolation) and the days (local time, UTC+5)
  OUTDIR/g/<var>_<k>.bin  the map fields, uint8 [step][row N→S][col W→E], 255 = no data; k = a (0–72 h), b (75–144 h), c (150–360 h)
Nothing is invented: a field the run did not have is left out and reported in meta.json (have / missing); NaN → 255 / null.
"""
import datetime as dt, json, math, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
TZ = dt.timedelta(hours=5)
# the regions in the agreed car-plate order (01, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 85, 90, 95) — the codes are never shown
ORDER = ['r13', 'r8', 'r9', 'r10', 'r7', 'r2', 'r1', 'r0', 'r12', 'r6', 'r11', 'r5', 'r4', 'r3']
GRID = dict(  # var: (scale, offset) — value = byte / scale - offset; p and d use a square-root scale (see decode in the app)
    t=(2, 50), c=(2.5, 0), u=(4, 32), v=(4, 32), g=(5, 0), m=(2.5, -950), h=(2.5, 0), f=(250, 0))
CHUNKS = dict(a=(0, 72), b=(75, 144), c=(150, 360))


def rh(t, td):
    a, b = 17.625, 243.04
    return np.clip(100 * np.exp(a * td / (b + td) - a * t / (b + t)), 0, 100)


def enc(x, scale, off):
    y = np.round((x + off) * scale)
    out = np.where(np.isfinite(y), np.clip(y, 0, 254), 255)
    return out.astype(np.uint8)


def enc_sqrt(x, k=25):   # precipitation (mm per interval) and snow water (mm): fine near zero, up to ~100 mm
    y = np.round(np.sqrt(np.maximum(x, 0)) * k)
    return np.where(np.isfinite(x), np.clip(y, 0, 254), 255).astype(np.uint8)


def r1(a, nd=1):
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


def main():
    fz, ez, stf, out = sys.argv[1:5]
    out = pathlib.Path(out); (out / 'p').mkdir(parents=True, exist_ok=True); (out / 'g').mkdir(exist_ok=True)
    F = np.load(fz, allow_pickle=True)
    run = dt.datetime.fromisoformat(str(F['run']).replace('Z', '')); steps = [int(s) for s in F['steps']]
    lat, lon = F['lat'].astype(float), F['lon'].astype(float)   # ascending
    have = set(str(p) for p in F['params'])
    def fld(p):
        if p not in F.files: return None
        a = F[p].astype(np.float32)
        return None if not np.isfinite(a).any() else a
    T = fld('2t'); TD = fld('2d'); U = fld('10u'); V = fld('10v'); C = fld('tcc'); TP = fld('tp'); SF = fld('sf'); PT = fld('ptype')
    G = fld('10fg') if fld('10fg') is not None else fld('10fg3'); MSL = fld('msl'); SD = fld('sd')
    MX = [fld(p) for p in ('mx2t3', 'mx2t6')]; MN = [fld(p) for p in ('mn2t3', 'mn2t6')]
    K = lambda a: a - 273.15 if a is not None and np.nanmean(a) > 150 else a
    T, TD = K(T), K(TD); MX = [K(a) for a in MX]; MN = [K(a) for a in MN]
    if MSL is not None and np.nanmean(MSL) > 2000: MSL = MSL / 100.0
    # accumulations from the run start → per interval (previous step to this one), mm
    def per(a):
        if a is None: return None
        d = np.diff(a, axis=0, prepend=a[:1]) * 1000.0; d[0] = np.nan
        return np.maximum(d, 0)
    P = per(TP); S = per(SF)
    if SD is not None: SD = SD * 1000.0   # m of water → mm (kg/m²)
    RH = rh(T, TD) if T is not None and TD is not None else None
    WS = np.hypot(U, V) if U is not None else None
    WD = (np.degrees(np.arctan2(-U, -V)) + 360) % 360 if U is not None else None   # where the wind blows FROM
    FR = np.where(P > 0.05, np.clip(S / np.maximum(P, 1e-6), 0, 1), np.nan) if P is not None and S is not None else None
    def comb(a, b):
        if a is None or b is None: return a if b is None else b
        return np.where(np.isfinite(a), a, b)
    TMX, TMN = comb(*MX), comb(*MN)   # the max/min since the previous step (3 h, then 6 h), whichever the step has
    times = [run + dt.timedelta(hours=s) for s in steps]

    # ---------- the map fields (rows N→S) ----------
    flip = lambda a: a[:, ::-1, :]
    fields = {}
    if T is not None: fields['t'] = enc(flip(T), *GRID['t'])
    if C is not None: fields['c'] = enc(flip(C), *GRID['c'])
    if U is not None: fields['u'] = enc(flip(U), *GRID['u']); fields['v'] = enc(flip(V), *GRID['v'])
    if G is not None: fields['g'] = enc(flip(G), *GRID['g'])
    if MSL is not None: fields['m'] = enc(flip(MSL), *GRID['m'])
    if RH is not None: fields['h'] = enc(flip(RH), *GRID['h'])
    if P is not None: fields['p'] = enc_sqrt(flip(P))
    if FR is not None: fields['f'] = enc(flip(FR), *GRID['f'])
    if SD is not None: fields['d'] = enc_sqrt(flip(SD), 20)
    chunks = {}
    for k, (a, b) in CHUNKS.items():
        idx = [i for i, s in enumerate(steps) if a <= s <= b]
        if not idx: continue
        chunks[k] = [idx[0], idx[-1] + 1]
        for v, arr in fields.items(): (out / 'g' / f'{v}_{k}.bin').write_bytes(np.ascontiguousarray(arr[idx]).tobytes())

    # ---------- places ----------
    D = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_directory.json'))
    regions = {r['id']: r for r in D['regions']}
    places = [p for p in D['places'] if p.get('lat') is not None]
    LOC = json.load(open(ROOT / 'tools' / 'mountains' / 'locations.json'))['locations']
    mountains = [l for l in LOC if l['country'] == 'UZ']
    E = np.load(ez, allow_pickle=True) if pathlib.Path(ez).exists() else None
    ens_ok = E is not None and int(E['members']) >= 40
    ens_names = [str(n) for n in E['names']] if E is not None else []
    esteps = [int(s) for s in E['steps']] if E is not None else []
    oro = {}
    try:
        OG = json.load(open(pathlib.Path(fz).with_suffix('.oro.json')))
        oro = OG
    except Exception: pass

    def node(la, lo):
        return int(np.argmin(np.abs(lat - la))), int(np.argmin(np.abs(lon - lo)))

    def day_of(t):   # the local calendar day of a moment
        return (t + TZ).date()

    def series(j, i, corr=0.0):
        g = lambda a, nd=1: r1(a[:, j, i], nd) if a is not None else None
        tt = (T[:, j, i] - corr) if T is not None else None
        out_ = dict(t=r1(tt), td=r1(TD[:, j, i] - corr) if TD is not None else None, rh=g(RH, 0), p=g(P, 1), fr=g(FR, 2), pt=g(PT, 0), c=g(C, 0), ws=g(WS, 1), wd=g(WD, 0),
                    g=g(G, 1), msl=g(MSL, 1), sd=g(SD, 1))
        return {k: v for k, v in out_.items() if v is not None}

    def days(j, i, eid=None, corr=0.0):
        """local days: min/max (from the step max/min when the run has them, else from the 3/6-hourly values — then «approx»),
        the precipitation sum and the snow part, the strongest wind and gust, the mean cloud, how many hours the run covers"""
        out_ = {}
        for k in range(1, len(steps)):
            t0, t1 = times[k - 1], times[k]; mid = t0 + (t1 - t0) / 2; d = day_of(mid)
            o = out_.setdefault(d, dict(h=0, n=0, tx=[], tn=[], ti=[], p=0.0, s=0.0, pn=0, ws=[], g=[], c=[]))
            o['h'] += (t1 - t0).total_seconds() / 3600; o['n'] += 1
            if TMX is not None and np.isfinite(TMX[k, j, i]): o['tx'].append(float(TMX[k, j, i]) - corr); o['tn'].append(float(TMN[k, j, i]) - corr)
            if T is not None: o['ti'].append(float(T[k, j, i]) - corr)
            if P is not None and np.isfinite(P[k, j, i]): o['p'] += float(P[k, j, i]); o['pn'] += 1
            if S is not None and np.isfinite(S[k, j, i]): o['s'] += float(S[k, j, i])
            if WS is not None: o['ws'].append(float(WS[k, j, i]))
            if G is not None and np.isfinite(G[k, j, i]): o['g'].append(float(G[k, j, i]))
            if C is not None: o['c'].append(float(C[k, j, i]))
        res = []
        # the ensemble per local day (members), from the 6-hourly ENS fields
        ED = {}
        if ens_ok and eid in ens_names:
            pi = ens_names.index(eid)
            et = E['t2'][:, :, pi]; ep = E['tp'][:, :, pi]
            ex = E['x_mx2t6'][:, :, pi] if 'x_mx2t6' in E.files and np.isfinite(E['x_mx2t6'][:, :, pi]).sum() > 100 else None
            en = E['x_mn2t6'][:, :, pi] if 'x_mn2t6' in E.files and np.isfinite(E['x_mn2t6'][:, :, pi]).sum() > 100 else None
            prev = np.zeros(et.shape[0], np.float32)
            for k, s in enumerate(esteps):
                t1 = run + dt.timedelta(hours=s); mid = t1 - dt.timedelta(hours=3); d = day_of(mid)
                o = ED.setdefault(d, dict(h=0, tx=[], tn=[], p=np.zeros(et.shape[0], np.float32)))
                o['h'] += 6
                o['tx'].append((ex[:, k] if ex is not None else et[:, k]) - corr); o['tn'].append((en[:, k] if en is not None else et[:, k]) - corr)
                o['p'] = o['p'] + np.maximum(ep[:, k] - prev, 0); prev = ep[:, k].copy()
        for d in sorted(out_):
            o = out_[d]
            if o['h'] < 12: continue   # less than half a day in the run: not shown as a day
            exact = len(o['tx']) == o['n']   # every interval of the day has the model's own max/min
            tx = max(o['tx']) if exact else (max(o['ti']) if o['ti'] else None)
            tn = min(o['tn']) if exact else (min(o['ti']) if o['ti'] else None)
            row = dict(d=d.isoformat(), h=round(o['h']), tx=None if tx is None else round(tx, 1), tn=None if tn is None else round(tn, 1),
                       p=round(o['p'], 1) if o['pn'] else None, s=round(o['s'], 1) if S is not None and o['pn'] else None,
                       ws=round(max(o['ws']), 1) if o['ws'] else None, g=round(max(o['g']), 1) if o['g'] else None, c=round(sum(o['c']) / len(o['c'])) if o['c'] else None)
            row['approx'] = not exact
            e = ED.get(d)
            if e and e['h'] >= 24:
                txm = np.nanmax(np.vstack(e['tx']), axis=0); tnm = np.nanmin(np.vstack(e['tn']), axis=0); pm = e['p']
                ok = np.isfinite(txm) & np.isfinite(pm)
                if ok.sum() >= 40:
                    q = lambda a: [round(float(np.percentile(a[ok], x)), 1) for x in (10, 50, 90)]
                    row['ens'] = dict(n=int(ok.sum()), tx=q(txm), tn=q(tnm), p=q(pm), pc=round(100 * float(np.mean(pm[ok] >= 1.0))), mx=ex is not None)
            res.append(row)
        return res

    byreg = {}
    plist = []
    for p in places:
        j, i = node(p['lat'], p['lon'])
        rec = dict(id=p['id'], g=[round(float(lat[j]), 3), round(float(lon[i]), 3)], z=oro.get(p['id']), s=series(j, i), d=days(j, i, p['id']))
        byreg.setdefault(p['region'], {})[p['id']] = rec
        plist.append(dict(id=p['id'], r=p['region'], k=p['kind'], uz=p['uz'], ru=p['ru'], cu=p.get('centre_uz'), cr=p.get('centre_ru'), lat=p['lat'], lon=p['lon'], e=p.get('elev'), pop=p.get('pop')))
    for r, recs in byreg.items():
        (out / 'p' / f'{r}.json').write_text(json.dumps(recs, ensure_ascii=False, separators=(',', ':')))
    mrecs = {}
    for m in mountains:
        j, i = node(m['lat'], m['lon']); z = oro.get('m-' + m['id'])
        corr = 0.0065 * (m['elev'] - z) if z is not None else 0.0   # colder above the model's terrain (6.5 °C/km), as the approved «Погода в горах»
        mrecs[m['id']] = dict(id=m['id'], uz=m['name']['uz'], ru=m['name']['ru'], kind=m['kind'], lat=m['lat'], lon=m['lon'], elev=m['elev'], z=z, corr=round(corr, 1),
                              g=[round(float(lat[j]), 3), round(float(lon[i]), 3)], s=series(j, i, corr), d=days(j, i, 'm-' + m['id'], corr))
    (out / 'p' / 'mountains.json').write_text(json.dumps(mrecs, ensure_ascii=False, separators=(',', ':')))

    st = json.load(open(stf))
    meta = dict(
        v=2, run=f'{run:%Y-%m-%dT%H:%MZ}', made=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}', res=str(F['res']), source=str(F['source']) if 'source' in F.files else '',
        steps=steps, times=[f'{t:%Y-%m-%dT%H:%MZ}' for t in times],
        have=sorted(have), fields=sorted(fields), missing=[p for p in ('10fg', 'msl', 'sd', '2d', 'sf', 'mx2t3') if p not in have and not (p == '10fg' and '10fg3' in have)],
        grid=dict(nx=len(lon), ny=len(lat), lon0=float(lon[0]), lon1=float(lon[-1]), lat0=float(lat[0]), lat1=float(lat[-1]), d=round(float(lon[1] - lon[0]), 3), chunks=chunks, enc=GRID),
        ens=dict(ok=bool(ens_ok), members=int(E['members']) if E is not None else 0, mx='x_mx2t6' in (E.files if E is not None else [])),
        regions=[dict(id=r, uz=regions[r]['uz'], ru=regions[r]['ru']) for r in ORDER], places=plist,
        mountains=[dict(id=m['id'], uz=m['name']['uz'], ru=m['name']['ru'], elev=m['elev'], lat=m['lat'], lon=m['lon']) for m in mountains],
        stations=st)
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
    print('run', meta['run'], meta['res'], '· fields', ' '.join(sorted(fields)), '· missing', meta['missing'], '· places', len(plist), '· ens', meta['ens'],
          '· size', sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) // 1024, 'KB')


if __name__ == '__main__':
    main()
