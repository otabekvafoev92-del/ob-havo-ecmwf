"""Demo of the professional designs for one place (the owner's brief: Bagdad district), from a fresh IFS 0.1° extract."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import products, render_pro, render_arctic
rec = json.load(open(sys.argv[1])); D = json.load(open(sys.argv[2])); out = pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
for p in rec['points']:
    P = products.place(rec, p); P['meta'] = dict(run=rec['run'], res=rec['res'], made=rec['made'])
    P['region'] = next({'ru': r['ru'], 'uz': r['uz']} for r in D['regions'] if r['id'] == p['region'])
    for L in ('ru', 'uz'):
        render_arctic.still(P, L, out / f"d14_arctic_{L}.png"); render_pro.meteogram(P, L, out / f"meteogram_arctic_{L}.png", arctic=True)
    print('hcc present:', any(v is not None for v in P['pro']['HC']), 'mcc present:', any(v is not None for v in P['pro']['MC']), 'days', len(P['days']))
