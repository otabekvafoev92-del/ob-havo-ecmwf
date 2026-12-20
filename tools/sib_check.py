"""Check (20.12.2026, the owner): is the Siberian anticyclone split in two, does it come to Uzbekistan, does its centre pass over it, is it colder next week?
ECMWF IFS HRES open data (0.25°), the latest 00/12 UTC run, 0–240 h every 12 h: mean sea-level pressure, 2 m temperature, temperature at 850 hPa.

Usage: python tools/sib_check.py OUT → OUT/sib.json (the centres and Tashkent by step), OUT/sib.png (the pressure maps of Asia, one per day)"""
import sys, json, pathlib, datetime as dt, concurrent.futures as cf
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'prob')); sys.path.insert(0, str(ROOT / 'tools'))
import fetch as F
from ecmwf7 import to_grid

STEPS = list(range(0, 241, 12))
UZ = (55.9, 73.2, 37.1, 45.6)


def run_240(now):
    for k in range(0, 6):
        r = (now - dt.timedelta(hours=12 * k)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=0 if r.hour < 12 else 12)
        d, h = r.strftime('%Y%m%d'), r.strftime('%H')
        if F.get(f'{F.ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-240h-oper-fc.index', tries=2): return r
    raise SystemExit('no run with 240 h')


def fields(run, s):
    d, h = run.strftime('%Y%m%d'), run.strftime('%H'); base = f'{F.ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-{s}h-oper-fc'
    idx = F.get(base + '.index'); out = {}
    if not idx: return s, out
    for line in idx.decode().strip().split('\n'):
        x = json.loads(line); k = x.get('param'); lv = str(x.get('levelist', ''))
        key = 'msl' if k == 'msl' else '2t' if k == '2t' else 't850' if (k == 't' and lv == '850') else None
        if key and key not in out:
            buf = F.get(base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1))
            if buf: out[key] = to_grid(F.decode(buf))
    return s, out


def ij(lat, lon): return int(round((90 - lat) / 0.25)), int(round((lon + 180) / 0.25)) % 1440


def highs(P, lo0=30, lo1=140, la0=30, la1=70, thr=1030.0):
    """the anticyclone centres in Asia: local maxima of the pressure (smoothed, 1°), at least thr hPa, at least 8° apart"""
    import cv2
    i0, j0 = ij(la1, lo0); i1, j1 = ij(la0, lo1); A = P[i0:i1 + 1, j0:j1 + 1] / 100.0
    A = cv2.GaussianBlur(A.astype(np.float32), (0, 0), 4); mx = cv2.dilate(A, np.ones((33, 33), np.uint8))
    rr, qq = np.nonzero((A >= mx - 1e-3) & (A >= thr)); c = sorted(((float(A[r, q]), la1 - r * 0.25, lo0 + q * 0.25) for r, q in zip(rr, qq)), reverse=True); kept = []
    for p, la, lo in c:
        if all(abs(la - a) > 8 or abs(lo - b) > 8 for _, a, b in kept): kept.append((round(p, 1), round(la, 2), round(lo, 2)))
    return kept[:4]


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    run = run_240(dt.datetime.now(dt.timezone.utc)); print('run', run, flush=True)
    with cf.ThreadPoolExecutor(8) as ex: got = dict(ex.map(lambda s: fields(run, s), STEPS))
    rows = []; i, j = ij(41.25, 69.25); ui0, uj0 = ij(UZ[3], UZ[0]); ui1, uj1 = ij(UZ[2], UZ[1])
    for s in STEPS:
        f = got.get(s, {})
        if 'msl' not in f: print('missing', s); continue
        t = run + dt.timedelta(hours=s); P = f['msl']
        uzP = P[ui0:ui1 + 1, uj0:uj1 + 1] / 100; T8 = f.get('t850'); T2 = f.get('2t')
        rows.append(dict(step=s, valid=t.strftime('%Y-%m-%d %HZ'), highs=highs(P), tash_msl=round(float(P[i, j]) / 100, 1),
                         uz_msl_max=round(float(uzP.max()), 1), uz_msl_mean=round(float(uzP.mean()), 1),
                         tash_t850=round(float(T8[i, j]) - 273.15, 1) if T8 is not None else None, tash_t2=round(float(T2[i, j]) - 273.15, 1) if T2 is not None else None,
                         uz_t850_mean=round(float(T8[ui0:ui1 + 1, uj0:uj1 + 1].mean()) - 273.15, 1) if T8 is not None else None))
        r = rows[-1]; print(r['valid'], 'H:', r['highs'], '| Tashkent', r['tash_msl'], 'hPa', r['tash_t850'], '°C@850', r['tash_t2'], '°C@2m', '| UZ max', r['uz_msl_max'], flush=True)
    (out / 'sib.json').write_text(json.dumps(dict(run=run.isoformat(), rows=rows), ensure_ascii=False, indent=1))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    sel = [s for s in STEPS if s % 24 == 0 and s in got and 'msl' in got[s]][:11]; fig, axs = plt.subplots(3, 4, figsize=(20, 12)); i0, j0 = ij(72, 30); i1, j1 = ij(25, 140)
    lon = np.arange(j0, j1 + 1) * 0.25 - 180; lat = 90 - np.arange(i0, i1 + 1) * 0.25
    for ax, s in zip(axs.flat, sel):
        P = got[s]['msl'][i0:i1 + 1, j0:j1 + 1] / 100; T = got[s].get('t850')
        if T is not None: ax.contourf(lon, lat, T[i0:i1 + 1, j0:j1 + 1] - 273.15, levels=np.arange(-36, 25, 4), cmap='RdBu_r')
        cs = ax.contour(lon, lat, P, levels=np.arange(980, 1070, 4), colors='k', linewidths=0.6); ax.clabel(cs, fontsize=6, fmt='%d')
        for p, la, lo in highs(got[s]['msl']): ax.text(lo, la, f'H\n{p:.0f}', color='blue', ha='center', va='center', fontsize=11, weight='bold')
        ax.add_patch(plt.Rectangle((UZ[0], UZ[2]), UZ[1] - UZ[0], UZ[3] - UZ[2], fill=False, ec='orange', lw=2))
        ax.set_title((run + dt.timedelta(hours=s)).strftime('%d.%m %HZ') + f'  +{s} h'); ax.set_aspect(1.6)
    for ax in axs.flat[len(sel):]: ax.axis('off')
    fig.suptitle(f'ECMWF IFS HRES {run:%Y-%m-%d %HZ}: давление на уровне моря (гПа) и температура на 850 гПа (°C); оранжевое — Узбекистан', fontsize=14)
    fig.tight_layout(); fig.savefig(out / 'sib.png', dpi=80)


if __name__ == '__main__':
    main()
