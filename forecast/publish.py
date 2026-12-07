"""Renders every forecast JSON on the «forecast» branch (SEAS5 fc.json, EC46 ec46_YYYY-MM.json) into bulletins and writes index.json for the bot:
  python -m forecast.publish branch_dir"""
import sys, json, pathlib, glob
from forecast.render import render
from forecast import fmap
from forecast.comment import comment

d = pathlib.Path(sys.argv[1]); items = []
for f in sorted(glob.glob(str(d / '*.json'))):
    name = pathlib.Path(f).stem
    if name in ('index',): continue
    fc = json.loads(pathlib.Path(f).read_text(encoding='utf-8'))
    if 'territories' not in fc or not fc.get('meta'): continue
    for t in fc['territories']:
        for x in t['decades']:
            if x: x['comment'] = {l: comment(x, l) for l in ('ru', 'uz', 'en')}
    pathlib.Path(f).write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding='utf-8')
    M = fc['meta']; src = 'seas5' if 'SEAS5' in M.get('model', '') else 'ec46'; key = f"{src}_{M['year']}-{M['month']:02d}"
    for l in ('ru', 'uz', 'en'): render(fc, l, d / f'{key}_{l}.png', d / f'{key}_{l}.svg')
    uz = next(t for t in fc['territories'] if t['id'] == 'UZ'); media = []; motion = False
    dly = d / f"ec46daily_{M['year']}-{M['month']:02d}.json"
    if src == 'ec46' and dly.exists():
        from forecast.motion import build as mbuild
        try:
            import numpy as np
            DD = json.loads(dly.read_text()); w_ = np.array(DD['w_uz'], float); w_ /= w_.sum(); raw = (np.array(DD['t'], float) * w_[:, None]).sum(axis=0)
            sh = {}
            for Dc, x in zip(fc['decades'], uz['decades']):
                ii = [i for i, dd in enumerate(DD['days']) if Dc['start'] <= dd <= Dc['end']]
                if x and ii: sh[Dc['start']] = x['t_med'] - float(raw[ii].mean())
            ks = sorted(sh); tshift = []
            for dd in DD['days']:
                cand = [k for k in ks if k <= dd] or ks[:1]; tshift.append(sh[cand[-1]] if cand else 0.0)
            for l in ('ru', 'uz', 'en'): mbuild(DD, d / f'{key}_motion_{l}.mp4', l, tshift=tshift)
            motion = True
        except Exception as e:
            print('motion failed', key, repr(e)); import shutil
            for x in d.glob('.mot_*'): shutil.rmtree(x, ignore_errors=True)
    for k, x in enumerate(uz['decades']):
        if not x: continue
        try: fmap.build(fc, d, k, ['ru', 'uz', 'en'], key, True); media.append(k + 1)
        except Exception as e: print('map/video failed', key, k + 1, repr(e))
    items.append(dict(key=key, json=pathlib.Path(f).name, source=src, model=M.get('model'), init=M.get('init') or M.get('run') or (M.get('updated') or '')[:10], members=M.get('members'), year=M['year'], month=M['month'],
                      decades=[dict(start=D['start'], end=D['end'], ok=bool(x)) for D, x in zip(fc['decades'], uz['decades'])], updated=M.get('updated'), synthetic=bool(M.get('synthetic')), media=media, snow=uz['decades'][media[0] - 1].get('snow_prob') is not None if media else False, motion=motion))
best = {}
for it in items:
    if it['key'] not in best or (it['updated'] or '') > (best[it['key']]['updated'] or ''): best[it['key']] = it
items = list(best.values())
(d / 'index.json').write_text(json.dumps(dict(items=items), ensure_ascii=False, indent=1), encoding='utf-8'); print(json.dumps(items, ensure_ascii=False)[:2000])
