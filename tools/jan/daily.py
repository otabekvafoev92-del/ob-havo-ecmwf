"""GEFS 6-hourly → daily (Asia/Tashkent days): means of the instantaneous fields, the day's 6-h precipitation sum, Tmax / Tmin from the
four 6-hourly 2 m values (approximate: the model's own max / min are not in geavg — noted wherever shown).
  python3 tools/jan/daily.py DIR → DIR/daily.npz"""
import datetime as dt, pathlib, sys
import numpy as np
d = pathlib.Path(sys.argv[1]); G = np.load(d / 'gefs.npz'); run = dt.datetime.fromisoformat(str(G['run'])); steps = G['steps']
loc = [run + dt.timedelta(hours=int(s) + 5) for s in steps]   # valid time, local
# the interval of a 6-h total ends at its step; a day gets the intervals that end in (00:00, 24:00] local … steps fall on 05, 11, 17, 23 local
days = sorted({(t - dt.timedelta(hours=1)).date() for t in loc}); full = [x for x in days if sum(1 for t in loc if (t - dt.timedelta(hours=1)).date() == x) == 4]
out = dict(run=str(G['run']), days=np.array([str(x) for x in full]), lat=G['lat'], lon=G['lon'])
for k in G.files:
    if k in ('run', 'steps', 'lat', 'lon'): continue
    a = G[k].astype(np.float32); D = []
    for x in full:
        ii = [i for i, t in enumerate(loc) if (t - dt.timedelta(hours=1)).date() == x]
        D.append(np.nansum(a[ii], 0) if k == 'tp' else np.nanmean(a[ii], 0))
        if k == 't2': out.setdefault('tmax', []).append(np.nanmax(a[ii], 0)); out.setdefault('tmin', []).append(np.nanmin(a[ii], 0))
    out[k] = np.array(D, np.float16)
out['tmax'] = np.array(out['tmax'], np.float16); out['tmin'] = np.array(out['tmin'], np.float16)
np.savez_compressed(d / 'daily.npz', **out); print('daily', full[0], '…', full[-1], len(full), 'days')
