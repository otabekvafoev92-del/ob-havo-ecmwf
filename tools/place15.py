"""On demand (the bot's «🎬 15 days» for a place): two videos in the look of the 15-day video (tools/prob15_video.py),
hour by hour, the chance of precipitation and the temperature —
  1) the whole country of the place (any country of the world), its biggest towns;
  2) the place itself, cut out close: its region and districts (Uzbekistan, Kazakhstan, Kyrgyzstan) or the towns around,
and sends them to the Telegram chat that asked.
Data: prob.npz (0.25°, Eurasia 20–190° E, 25–82° N) or glob.npz (0.5°, the world), wx.npz, fog.npz (optional).
Usage: python tools/place15.py DATA_DIR OUT --lang ru --lat 41.31 --lon 69.28 --name Ташкент [--iso UZ] [--chat ID]"""
import sys, os, json, math, pathlib, argparse, subprocess, multiprocessing as mp
import numpy as np
from matplotlib.path import Path as MPath

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'prob'))
import prob15_video as PV
from uz_names import uz_name

GW = json.load(open(ROOT / 'prob' / 'geo_world.json')); GP = json.load(open(ROOT / 'prob' / 'geo_prob.json'))
GC = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']; GA = json.load(open(ROOT / 'prob' / 'geo_admin.json'))
TZC = {'UZ': 5, 'KZ': 5, 'KG': 6, 'TJ': 5, 'TM': 5, 'AZ': 4, 'AM': 4, 'GE': 4, 'TR': 3, 'BY': 3, 'MD': 2, 'UA': 2, 'AF': 4.5, 'IR': 3.5, 'CN': 8, 'IN': 5.5, 'RU': 3}
TZN = {'UZ': {'ru': 'по Ташкенту', 'uz': 'Toshkent vaqti'}}
AR = (PV.MAP[2] * PV.W) / (PV.MAP[3] * PV.H)  # the map's width : height
# the continents of the bot: the box to show and the centre of the equal-area map (Lambert azimuthal)
CONT = {'EU': dict(b=(-24, 45, 34, 71), c=(10, 52), ru='Европа', uz='Yevropa', tz=1), 'AS': dict(b=(32, 146, -8, 68), c=(90, 38), ru='Азия', uz='Osiyo', tz=5, main=('Ташкент', 'Toshkent', 41.31, 69.28)),
        'AF': dict(b=(-19, 52, -36, 38), c=(17, 2), ru='Африка', uz='Afrika', tz=2), 'NA': dict(b=(-168, -52, 8, 72), c=(-100, 45), ru='Северная Америка', uz='Shimoliy Amerika', tz=-6),
        'world': dict(b=(-180, 180, -58, 82), c=(0, 0), ru='Весь мир', uz='Butun dunyo', tz=5, proj='+proj=eqearth +lon_0=0 +datum=WGS84 +units=m', main=('Ташкент', 'Toshkent', 41.31, 69.28)),
        'SA': dict(b=(-82, -34, -56, 13), c=(-60, -20), ru='Южная Америка', uz='Janubiy Amerika', tz=-4), 'OC': dict(b=(112, 179, -47, -9), c=(142, -28), ru='Австралия и Океания', uz='Avstraliya va Okeaniya', tz=10)}


CBOX = (48.0, 82.0, 28.0, 54.0)  # the Central Asia pack is Natural Earth clipped to this box: its cut edges are NOT borders (13.12.2026: a straight «border» at 54°N, 48°E and 82°E on the Kazakhstan map)


def _inside_box(c):
    a = np.concatenate([np.asarray(r, float) for r in c['rings']]); e = 1e-6
    return a[:, 0].min() > CBOX[0] + e and a[:, 0].max() < CBOX[1] - e and a[:, 1].min() > CBOX[2] + e and a[:, 1].max() < CBOX[3] - e


def rings_of(iso):
    """a country's outline for drawing: the detailed Central Asia pack only where the country lies wholly inside its box, else the world pack (whole countries)"""
    c = GC.get(iso)
    if not (c and _inside_box(c)): c = GW['countries'].get(iso) or c
    return [np.asarray(r, float) for r in (c['rings'] if c else [])]


def neighbours(iso):
    """every other country once, by the same rule as rings_of (no clipped pieces, no two copies of one country)"""
    out = []
    for k in sorted(set(GC) | set(GW['countries'])):
        if k != iso: out += rings_of(k)
    return out


def country_at(lat, lon):
    for iso, c in list(GC.items()) + list(GW['countries'].items()):
        if any(MPath(np.asarray(r)).contains_point((lon, lat)) for r in c['rings']): return iso
    return None


def cname(iso, lang):
    c = GW['countries'].get(iso) or GC.get(iso) or {}
    return c.get('ru') or c.get('name') or iso if lang == 'ru' else c.get('name') or iso


def towns_of(iso, box=None, n=12):
    seen, out = set(), []
    for p in sorted(GP['places'] + GW['places'], key=lambda p: (-(p.get('cap') or 0) // 2, -p.get('pop', 0))):
        if p.get('iso') != iso or p['en'] in seen: continue
        if box and not (box[0] < p['lon'] < box[1] and box[2] < p['lat'] < box[3]): continue
        seen.add(p['en']); out.append((p.get('ru') or p['en'], uz_name(p), p['lat'], p['lon']))
        if len(out) >= n: break
    return out


def spread(towns, min_deg):
    """Keep the towns at least min_deg apart (the first, the biggest or the chosen one, always stays)."""
    out = []
    for t in towns:
        if all(math.hypot((t[3] - o[3]) * math.cos(math.radians(t[2])), t[2] - o[2]) >= min_deg for o in out): out.append(t)
    return out


def fit(lo0, lo1, la0, la1, pad=0.08):
    """The map's latitude range and centre longitude that show the box whole at the map's width : height."""
    cl = math.cos(math.radians((la0 + la1) / 2)); w, h = (lo1 - lo0) * cl, la1 - la0
    w, h = w * (1 + 2 * pad), h * (1 + 2 * pad)
    if w / h > AR: h = w / AR
    mid = (la0 + la1) / 2
    return (max(-85, mid - h / 2), min(85, mid + h / 2)), (lo0 + lo1) / 2


def national_outline(iso):
    """the country's outline from the SAME source as its regions (the union of the regions): neighbouring maps draw the shared border a little
    differently, which showed as doubled lines — so for a country with regions there is one set of lines only."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except Exception: return None
    polys = []
    for a in GA[iso]['adm1']:
        for r in a['r']:
            try: polys.append(Polygon(r).buffer(0))
            except Exception: pass
    u = unary_union(polys); gs = list(u.geoms) if hasattr(u, 'geoms') else [u]
    return [np.asarray(g.exterior.coords) for g in gs if len(g.exterior.coords) > 8]


def borders(iso, adm2=False):
    if iso in GA:  # one source: the regions' own lines, the outline = their union; no neighbours' copies of the same border
        out = [(neighbours(iso), '#a3acb6', 1.0, 3), ([np.asarray(r) for a in GA[iso]['adm1'] for r in a['r']], '#7f8b97', 1.1 if adm2 else 0.9, 3.05)]  # the neighbours too (Uzbekistan, Russia, China… were missing)
        ol = national_outline(iso)
        out.append((ol if ol else rings_of(iso), '#1c2633', 2.6, 3.3))
        return out
    # the neighbours: the detailed Central Asia pack where it has the country, the world pack elsewhere (one line per border)
    out = [(neighbours(iso), '#a3acb6', 1.0, 3)]
    if iso in GP['admin1']: out.append(([np.asarray(r) for r in GP['admin1'][iso]], '#b7c0ca', 0.8, 3.05))
    out.append((rings_of(iso), '#1c2633', 2.6, 3.3))
    return out


def levels(lang, a, b):
    """the sound's levels (prob/sound.py) of frames a…b−1, the same as prob15_video.encode makes for the whole video"""
    import sound
    C = PV.CTX; V = C['videos'][lang]; mi = next((k for k, tw in enumerate(C['towns']) if tw[0] == C['main']), 0); lv = []
    for fr in V['frames'][a:b]:
        p_, t_, st_, _f = fr['towns'][mi]; l_ = sound.from_series([p_], [t_], [3.0])[0]; l_['storm'] = 1.0 if st_ else 0.0
        if fr.get('Cl') is not None: tw = C['towns'][mi]; l_['cloud'] = float(np.clip(fr['Cl'][np.abs(C['LATu'] - tw[2]).argmin(), np.abs(C['LONu'] - tw[3]).argmin()], 0, 1))
        lv += [{k: float(v) for k, v in l_.items()}] * max(1, int(round(fr['d'] / 0.1)))
    return lv


def render(data, out, lang, view):
    """The whole video here, or with P15_PART=k/n only the k-th of n parts of its frames: seg_k.mp4 (no sound) + seg_k.json (its sound levels);
    tools/seg_join.py joins the parts. Several machines drawing one video side by side: ~n times faster."""
    npz = data / ('prob.npz' if view['src'] == 'prob' else 'glob.npz')
    PV.FOG = str(data / 'fog.npz') if (data / 'fog.npz').exists() else None
    PV.main(str(npz), str(data / 'wx.npz'), str(out), [lang], only=int(os.environ.get('P15_ONLY', 0)) or None, view=view)
    name = out / f"{view['stem']}{ {'temp': '_t', 'cloud': '_c'}.get(os.environ.get('P15_MODE', ''), '')}_{lang}.mp4"
    V = PV.CTX['videos'][lang]; nf = len(V['frames']); part = os.environ.get('P15_PART', '')
    if part:
        k, n = map(int, part.split('/')); a, b = nf * k // n, nf * (k + 1) // n
        with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool: list(pool.imap_unordered(PV.draw, [(lang, i) for i in range(a, b)], chunksize=2))
        fd = pathlib.Path(V['dir']); lst = fd / 'list.txt'
        lst.write_text(''.join(f"file '{i:04d}.png'\nduration {V['frames'][i]['d']}\n" for i in range(a, b)) + f"file '{b - 1:04d}.png'\n")
        seg = out / f'seg_{k}.mp4'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '20', '-maxrate', '1600k', '-bufsize', '3200k',
                        '-preset', 'medium', '-tune', 'animation', '-g', '60', str(seg)], check=True)
        json.dump(dict(lv=levels(lang, a, b), mode=PV.CTX.get('mode'), name=name.name), open(out / f'seg_{k}.json', 'w'))
        print('part', part, 'frames', a, b, seg, seg.stat().st_size // 1024, 'KB', flush=True)
        return seg
    jobs = [(lang, i) for i in range(nf)]
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        list(pool.imap_unordered(PV.draw, jobs, chunksize=4))
        r = pool.apply(PV.encode, (lang,))
    print(r, flush=True)
    return name


def src_for(la, lo):
    return 'prob' if 22 <= lo[0] and lo[1] <= 188 and 27 <= la[0] and la[1] <= 80 else 'glob'


def continent(data, out, code, lang):
    """The 15-day hourly video of a continent: the world data (0.5°), so the precipitation fills the whole map; an equal-area map."""
    C = CONT[code]; X = PV.TX[lang]; b = C['b']
    CN = {'EU': ('Europe',), 'AS': ('Asia',), 'AF': ('Africa',), 'NA': ('North America',), 'SA': ('South America',), 'OC': ('Oceania',)}.get(code)  # the continent's own towns only
    inc = lambda p: CN is None or (GW['countries'].get(p.get('iso'), {}).get('cont') in CN)
    big = sorted([p for p in GW['places'] if b[0] < p['lon'] < b[1] and b[2] < p['lat'] < b[3] and inc(p)], key=lambda p: (-(p.get('cap') or 0), -p.get('pop', 0)))
    towns = spread(([C['main']] if C.get('main') else []) + [(p.get('ru') or p['en'], uz_name(p), p['lat'], p['lon']) for p in big], (b[3] - b[2]) / 9)[:14 if not C.get('main') else 18]
    nb = [np.asarray(r, float) for c in GW['countries'].values() for r in c['rings']]
    view = dict(proj=C.get('proj') or f"+proj=laea +lat_0={C['c'][1]} +lon_0={C['c'][0]} +datum=WGS84 +units=m", bounds=b, globe=code == 'world', towns=towns, main=towns[0][0], borders=[(nb, '#7d8995', 0.7, 3)],
                off=C['tz'], stem=f'country_{code}', src='glob', intro2={lang: {'ru': f"на 15 дней: {C['ru']}", 'uz': f"15 kunga: {C['uz']}"}[lang]}, sig=1.3, title={lang: f"{C[lang]} · {X['title']}"}, tzl={lang: ({'ru': 'по Ташкенту', 'uz': 'Toshkent vaqti'} if code == 'world' else {'ru': f"UTC{C['tz']:+d}", 'uz': f"UTC{C['tz']:+d}"})[lang]},
                chart_t={lang: X['chart'].replace('Ташкент', towns[0][0]).replace('Toshkent', towns[0][1])})
    PV.FOG = None
    f = render(data, out, lang, view); print('continent', code, f, flush=True); return f


CITY_TSH = {'Bektemir tumani', 'Chilonzor tumani', 'Mirobod tumani', 'Sergeli tumani', 'Uchtepa tumani', 'Yashnobod tumani'}  # Tashkent city districts the data files under the oblast


def eff_parent(iso, d):
    return 13 if iso == 'UZ' and d['name'].get('uz') in CITY_TSH else d.get('p')


def adm1_at(iso, lon, lat):
    """id of the smallest region polygon holding the point (the city is an enclave of the oblast)."""
    best = None
    for a_ in GA.get(iso, {}).get('adm1', []):
        for r in a_['r']:
            xs = [q[0] for q in r]; ys = [q[1] for q in r]
            if not (min(xs) <= lon <= max(xs) and min(ys) <= lat <= max(ys)): continue
            inside = False; j = len(r) - 1
            for i in range(len(r)):
                if (r[i][1] > lat) != (r[j][1] > lat) and lon < (r[j][0] - r[i][0]) * (lat - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]: inside = not inside
                j = i
            if inside:
                area = (max(xs) - min(xs)) * (max(ys) - min(ys))
                if best is None or area < best[0]: best = (area, a_['id'])
    return best[1] if best else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('data'); ap.add_argument('out'); ap.add_argument('--lang', default='ru')
    ap.add_argument('--lat', type=float); ap.add_argument('--lon', type=float); ap.add_argument('--name', default=''); ap.add_argument('--iso', default='')
    ap.add_argument('--chat', default=''); ap.add_argument('--only', default=''); ap.add_argument('--cont', default='')
    a = ap.parse_args(); data, out = pathlib.Path(a.data), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); lang = a.lang
    if a.cont: return continent(data, out, a.cont, lang)
    iso = a.iso or (country_at(a.lat, a.lon) if a.lat is not None else 'UZ') or 'UZ'
    X = PV.TX[lang]; cn = cname(iso, lang); off = TZC.get(iso, round((a.lon if a.lon is not None else 64) / 15))
    tz = TZN.get(iso, {}).get(lang) or ({'ru': 'местное время', 'uz': 'mahalliy vaqt'}[lang])
    files = []
    # 1) the country
    R = rings_of(iso)
    if a.only in ('', 'country') and R:
        big = max(R, key=lambda r: len(r)); keep = [r for r in R if len(r) >= 0.15 * len(big)]  # far small islands do not stretch the map
        P_ = np.concatenate(keep); lo0, lo1, la0, la1 = P_[:, 0].min(), P_[:, 0].max(), P_[:, 1].min(), P_[:, 1].max()
        lat, lc = fit(lo0, lo1, la0, la1)
        cl = math.cos(math.radians(sum(lat) / 2)); span = (lat[1] - lat[0]) / cl * AR
        towns = spread(towns_of(iso, (lo0, lo1, la0, la1), 24), (lat[1] - lat[0]) / 14)[:12]
        if iso == 'UZ': towns = PV.TOWNS
        if towns:
            view = dict(lat=lat, lc=lc, towns=towns, main=towns[0][0], borders=borders(iso), off=off, intro2={lang: {'ru': f'на 15 дней: {cn}', 'uz': f'15 kunga: {cn}'}[lang]}, stem=f'country_{iso}', src=src_for(lat, (lc - span / 2, lc + span / 2)),
                        title={lang: f"{cn} · {X['title']}"}, tzl={lang: tz}, chart_t={lang: X['chart'].replace('Ташкент', towns[0][0 if lang == 'ru' else 1]).replace('Toshkent', towns[0][1])})
            files.append(('country', render(data, out, lang, view)))
    # 2) the place, close: its region and districts
    if a.only in ('', 'place') and a.lat is not None:
        h = 0.32 if (iso == 'UZ' and a.lat is not None and adm1_at(iso, a.lon, a.lat) == 13) else 1.3; sh = -0.015 if h < 0.4 else 0.0; lat = (a.lat - h / 2 + sh, a.lat + h / 2 + sh); cl = math.cos(math.radians(a.lat)); span = h / cl * AR; lc = a.lon  # the city: a little lower, the southern labels keep inside the frame
        mg = 0.01 if h < 0.4 else None  # the city: the districts lie close, nothing may be cut at the frame's edge
        box = (lc - span / 2 + (mg or 0.15), lc + span / 2 - (mg or 0.15), lat[0] + (mg or 0.1), lat[1] - (mg or 0.1))
        nm = a.name or 'Место'
        me = (nm, nm, a.lat, a.lon); near = []
        if iso in GA:  # the districts' centres around
            pid = adm1_at(iso, a.lon, a.lat)
            for d in GA[iso]['adm2']:
                lo_, la_ = d['c']; n_ = d['name']
                if pid == 13 and n_.get('uz') == 'Yunusobod tumani': lo_, la_ = 69.285, 41.355  # the data's centre lies on the city's own marker; the district itself is the northern one
                if pid is not None and eff_parent(iso, d) != pid: continue  # only the districts of the same region (city districts are not the oblast's)
                if box[0] < lo_ < box[1] and box[2] < la_ < box[3]: near.append((n_['ru'], n_.get('uz') or n_['ru'], la_, lo_))
        near += [t for t in towns_of(iso, box, 30)] if not (iso == 'UZ' and pid == 13) else []
        city = iso == 'UZ' and adm1_at(iso, a.lon, a.lat) == 13
        if city: near.append(('Янгихаёт р-н', 'Yangihayot tumani', 41.19, 69.22))  # the 12th city district is missing in the data
        near.sort(key=lambda t: math.hypot((t[3] - a.lon) * cl, t[2] - a.lat))  # the nearest first
        towns = spread([me] + near, 0.015 if city else 0.11)[:14 if city else 10]
        view = dict(lat=lat, lc=lc, up=6, sig=5.0, towns=towns, main=nm, intro2={lang: {'ru': f'на 15 дней: {nm}', 'uz': f'15 kunga: {nm}'}[lang]}, borders=borders(iso, adm2=True), off=off, stem='place', src=src_for(lat, (lc - span / 2, lc + span / 2)),
                    title={lang: f"{nm} · {X['title']}"}, tzl={lang: tz}, chart_t={lang: X['chart'].replace('Ташкент', nm).replace('Toshkent', nm)})
        files.append(('place', render(data, out, lang, view)))
    json.dump([[k, str(f)] for k, f in files], open(out / 'files.json', 'w'))
    tok = os.environ.get('TELEGRAM_BOT_TOKEN')
    if a.chat and tok:
        import requests
        cap = {'country': {'ru': f'🎬 {cn}: вероятность осадков и температура на 15 дней по часам', 'uz': f'🎬 {cn}: 15 kunga soatma-soat yog‘in ehtimoli va harorat'},
               'place': {'ru': f'📍 {a.name}: вероятность осадков и температура на 15 дней по часам', 'uz': f'📍 {a.name}: 15 kunga soatma-soat yog‘in ehtimoli va harorat'}}
        for k, f in files:
            with open(f, 'rb') as fh:
                r = requests.post(f'https://api.telegram.org/bot{tok}/sendVideo', data=dict(chat_id=a.chat, caption=cap[k][lang], supports_streaming='true', width=1920, height=1080),
                                  files=dict(video=(f.name, fh, 'video/mp4')), timeout=300)
            print('telegram', k, r.status_code, r.text[:200], flush=True)


if __name__ == '__main__':
    main()
