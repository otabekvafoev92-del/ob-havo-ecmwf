"""«Yog‘in va harorat · 7 kun» — a new project in the 15-day video's format (tools/prob15_video.py), for the coming 7 days:
rain in greens (snow stays violet, wet snow raspberry), Uzbekistan closer (a tighter box, a taller map, a lower chart) and bigger towns.
Usage: python tools/uz7_video.py prob.npz wx.npz OUTDIR ru,uz [fog.npz]  →  OUTDIR/uz7_<lang>.mp4"""
import sys, os, pathlib, multiprocessing as mp
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ['P15_MODE'] = 'prob'
import prob15_video as P

GREEN = ['#dcf2d4', '#a6dc95', '#5dbd5f', '#2a9145', '#1d6e37']  # light spring green → deep green (the 15-day video's blues)
LIGHT = os.environ.get('MAPSTYLE', '') in ('relief', 'atlas')  # the new styles keep the rain blue
if not LIGHT:
    P.RAIN = GREEN
    P.RR = P._ramp(GREEN[:4] + ['#145a2b'])
P.TSTOPS = [(-15, '#4b2a8f'), (-5, '#2f5fc4'), (0, '#3f8fdd'), (7.49, '#3577c7'), (7.5, '#e7a823'), (18, '#e3871a'), (25, '#e0601b'), (32, '#c0262d')]  # no green circles on the green rain: blue up to +7°, then amber
TOWNS = P.TOWNS
VIEW = dict(stem='uz7', hours=7 * 24 + 6, days=7, lat=(36.88, 45.62), lc=64.9, map=(0.0, 0.178, 0.80 if LIGHT else 1.0, 0.70 if LIGHT else 0.728), panel=LIGHT, ldy=0.03, ch=0.075, fs=1.32,
            title={'uz': 'Yog‘ingarchilik ehtimoli va harorat · 7 kun', 'ru': 'Вероятность осадков и температура · 7 дней'},
            intro2={'uz': 'butun O‘zbekiston bo‘yicha 7 kunga', 'ru': 'на 7 дней по всему Узбекистану'})

if __name__ == '__main__':
    npz, wxp, outd = sys.argv[1:4]; langs = (sys.argv[4] if len(sys.argv) > 4 else 'ru,uz').split(',')
    P.FOG = sys.argv[5] if len(sys.argv) > 5 else None
    pathlib.Path(outd).mkdir(parents=True, exist_ok=True)
    P.main(npz, wxp, outd, langs, view=VIEW)
    jobs = [(l, i) for l in langs for i in range(len(P.CTX['videos'][l]['frames']))]; print(len(jobs), 'frames', flush=True)
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        for n_, _ in enumerate(pool.imap_unordered(P.draw, jobs, chunksize=4)):
            if n_ % 200 == 0: print('frames', n_, '/', len(jobs), flush=True)
        for r in pool.imap_unordered(P.encode, langs): print(r, flush=True)
