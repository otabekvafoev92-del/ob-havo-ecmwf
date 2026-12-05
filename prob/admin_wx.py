"""The weather by regions (oblasts) and districts of Uzbekistan, Kazakhstan and Kyrgyzstan, for today and tomorrow.
Called by prob/hourly.py with the region's hourly fields (the same numbers as the hourly video and the interactive map):
  out/hr/<region>_admin.json         every region and district: lowest/highest temperature, chance of rain or snow, wind
  out/hr/<region>_geo.json           the region and district borders with their names (the interactive map draws them)
  out/hr/<region>_adm_<lang>_<k>.png the map of the regions for today (k=0) and tomorrow (k=1), Full HD
Borders: geoBoundaries (CC BY 4.0)."""
import sys as _s, pathlib as _p; _s.path.insert(0, str(_p.Path(__file__).resolve().parents[1] / 'tools')); import geoframe; geoframe.install()  # lat/lon labels outside every map
import datetime as dt, json, pathlib
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
COUNTRIES = ('UZ', 'KZ', 'KG')
TX = {'ru': dict(title='Погода по регионам', today='Сегодня', tomorrow='Завтра', leg='Вероятность осадков за день: синий — дождь, сиреневый — снег', low='без осадков', ttitle='Температура по регионам', tleg='Средняя температура дня, °C'),
      'uz': dict(title='Viloyatlar bo‘yicha ob-havo', today='Bugun', tomorrow='Ertaga', leg='Kunlik yog‘in ehtimoli: ko‘k — yomg‘ir, binafsha — qor', low='yog‘insiz', ttitle='Viloyatlar bo‘yicha harorat', tleg='Kunning o‘rtacha harorati, °C'),
      'tr': dict(title='Bölgelere göre hava', today='Bugün', tomorrow='Yarın', leg='Günlük yağış olasılığı: mavi — yağmur, mor — kar', low='yağışsız', ttitle='Bölgelere göre sıcaklık', tleg='Günün ortalama sıcaklığı, °C')}
SHORT = {'ru': [(' обл.', ''), ('Восточно-Казахстанская', 'Вост.-Казахстанская'), ('Западно-Казахстанская', 'Зап.-Казахстанская'), ('Северо-Казахстанская', 'Сев.-Казахстанская')],
         'uz': [(' viloyati', ''), (' shahri', '')], 'tr': [(' bölgesi', '')]}


def load(region):
    g = json.load(open(HERE / 'geo_admin.json'))
    return g.get(region)


def cells_of(rings, LON, LAT):
    """The grid points inside a unit (any of its rings); a small unit with no point gets the nearest one."""
    from matplotlib.path import Path
    pts = np.c_[LON.ravel(), LAT.ravel()]; m = np.zeros(len(pts), bool)
    for r in rings:
        a = np.asarray(r); bb = (pts[:, 0] >= a[:, 0].min()) & (pts[:, 0] <= a[:, 0].max()) & (pts[:, 1] >= a[:, 1].min()) & (pts[:, 1] <= a[:, 1].max())
        if bb.any(): m[np.flatnonzero(bb)[Path(a).contains_points(pts[bb])]] = True
    return np.flatnonzero(m)


def stats(R, loc, win_day, Pw, idx, c):
    """Per day (today, tomorrow): [tmin, tmax, chance %, snow 0/1, wind max] over the unit's grid points."""
    if not len(idx):  # nothing inside (a city district): the nearest point to its centre
        d = (R.LON - c[0]) ** 2 + (R.LAT - c[1]) ** 2; idx = np.array([int(np.argmin(d))])
    T = R.T.reshape(R.T.shape[0], -1)[:, idx] if getattr(R, 'T', None) is not None else None
    W = R.Wd.reshape(R.Wd.shape[0], -1)[:, idx] if getattr(R, 'Wd', None) is not None else None
    P = np.clip(R.P.reshape(R.P.shape[0], -1)[:, idx], 0, 100)
    out = []
    for k in range(2):
        dd = loc[0].date() + dt.timedelta(days=k); h = [i for i, t in enumerate(loc) if t.date() == dd]
        if not h: out.append(None); continue
        tmin = float(np.nanmean(np.nanmin(T[h], 0))) if T is not None else None
        tmax = float(np.nanmean(np.nanmax(T[h], 0))) if T is not None else None
        # the day's chance: the model windows of that day (the rule of the daily texts), the wetter quarter of the unit
        wd = [i for i, d_ in enumerate(win_day) if d_ == dd]
        Pd = Pw.reshape(Pw.shape[0], -1)[wd][:, idx] if wd else P[h]
        p = float(np.nanmax(np.nanpercentile(Pd, 75, axis=1)))
        wet = [i for i in h if np.nanpercentile(P[i], 75) >= 30] or h
        snow = int(T is not None and float(np.nanmean(T[wet])) <= 0.5)
        w = float(np.nanmax(np.nanmean(W[h], 1))) if W is not None else 0.0
        out.append([round(tmin, 1) if tmin is not None else None, round(tmax, 1) if tmax is not None else None, int(round(p)), snow, round(w, 1)])
    return out


RUSH = {'am': (7, 10), 'pm': (16, 21)}  # the rush hours of Tashkent, local hours: 07-10 and 16-21


def road_index(R, loc, idx, c):
    """The weather's weight on the roads in the rush hours, 1-10 (not the traffic itself): for [today, tomorrow] x [morning, evening] a list
    [score, chance %, snow 0/1, ice 0/1, wind, mean temperature]. Rain and above all snow slow the traffic, black ice and strong wind more."""
    if not len(idx):
        d = (R.LON - c[0]) ** 2 + (R.LAT - c[1]) ** 2; idx = np.array([int(np.argmin(d))])
    T = R.T.reshape(R.T.shape[0], -1)[:, idx] if getattr(R, 'T', None) is not None else None
    W = R.Wd.reshape(R.Wd.shape[0], -1)[:, idx] if getattr(R, 'Wd', None) is not None else None
    P = np.clip(R.P.reshape(R.P.shape[0], -1)[:, idx], 0, 100)
    res = []
    for k in range(2):
        dd = loc[0].date() + dt.timedelta(days=k); row = []
        for key, (h0, h1) in RUSH.items():
            h = [i for i, t in enumerate(loc) if t.date() == dd and h0 <= t.hour < h1]
            if not h: row.append(None); continue
            p = float(np.nanmax(np.nanmean(P[h], 1))); t = float(np.nanmean(T[h])) if T is not None else 5.0; w = float(np.nanmax(np.nanmean(W[h], 1))) if W is not None else 0.0
            snow = int(t <= 0.5); wet = p >= 30
            ice = int(wet and -2.0 <= t <= 1.0 or (t <= -4 and p >= 20))  # wet at about freezing: glaze; heavy frost with some snow
            sc = 1.0
            if wet: sc += (2 + 3 * (p - 30) / 70) if snow else (1 + 2 * (p - 30) / 70)
            if ice: sc += 2
            if w >= 8: sc += 1 if w < 12 else 2
            row.append([int(round(min(10, sc))), int(round(p)), snow, ice, round(w, 1), round(t, 1)])
        res.append(row)
    return res


def build(R, region, loc, win_day, Pw, out, langs, run):
    """Everything for one country; Pw = the precipitation chance on the model windows (before the hours)."""
    G = load(region)
    if not G: return None
    LON, LAT = R.LON, R.LAT
    res = {'region': region, 'run': run.strftime('%Y-%m-%dT%H:00Z'), 'days': [(loc[0].date() + dt.timedelta(days=k)).isoformat() for k in range(2)], 'adm1': [], 'adm2': []}
    for a in G['adm1']:
        res['adm1'].append({'id': a['id'], 'name': a['name'], 'c': a['c'], 'v': stats(R, loc, win_day, Pw, cells_of(a['r'], LON, LAT), a['c'])})
    for a in G['adm2']:
        res['adm2'].append({'p': a['p'], 'name': a['name'], 'c': a['c'], 'v': stats(R, loc, win_day, Pw, cells_of(a['r'], LON, LAT), a['c'])})
    if region == 'UZ':  # the rush-hour weather index for the districts of Tashkent (the bot's "roads" button)
        try:
            res['road'] = [{'name': a['name'], 'v': road_index(R, loc, cells_of(a['r'], LON, LAT), a['c'])} for a in G['adm2'] if 41.15 < a['c'][1] < 41.45 and 69.05 < a['c'][0] < 69.45]
            res['road_all'] = {'name': {'ru': 'Ташкент', 'uz': 'Toshkent'}, 'v': road_index(R, loc, np.array([], int), (69.27, 41.31))}
        except Exception as e: print('road index failed:', e, flush=True)
    json.dump(res, open(out / f'{region}_admin.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump({'adm1': [{'id': a['id'], 'name': a['name'], 'c': a['c'], 'r': a['r']} for a in G['adm1']],
               'adm2': [{'p': a['p'], 'name': a['name'], 'c': a['c'], 'r': a['r']} for a in G['adm2']]},
              open(out / f'{region}_geo.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    for lang in langs:
        for k in range(2):
            for md, nm_ in (('p', 'adm'), ('t', 'admt')):  # the chance of precipitation and the temperature: the same map, another colouring
                try: picture(R, G, res, region, lang, k, loc, out / f'{region}_{nm_}_{lang}_{k}.png', md)
                except Exception as e: print('admin picture failed', region, lang, k, md, e, flush=True)
    print('admin', region, len(res['adm1']), 'regions', len(res['adm2']), 'districts', flush=True)
    return res


_BORDERS = {}


def borders(P_, G, region, g1=0.11, g2=0.03):
    """Three layers of borders, each line exactly once: country (the outline), regions, districts.
    The source polygons do not meet: neighbouring regions are up to 0.2° apart (the source is simplified), so drawing each polygon's own outline gives two parallel lines.
    Instead: the country = the regions joined (gaps closed, holes filled); it is then PARTITIONED among the regions (and every region among its districts): each unit grown a little,
    overlaps to the larger unit, what is still left over goes to the neighbour it touches most. Neighbours then share one and the same edge, and one line is drawn for it.
    Returns the districts' fills and the lines in map coordinates: outline (country), r_lines (regions' inner borders), d_lines (districts' inner borders)."""
    key = region
    if key in _BORDERS: return _BORDERS[key]
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    def parts(g): return [] if g is None or g.is_empty else (list(g.geoms) if hasattr(g, 'geoms') else [g])
    def units(L): return [unary_union([Polygon(P_(r)).buffer(0) for r in a['r']]) for a in L]
    def fill_holes(g): return unary_union([Polygon(q.exterior) for q in parts(g) if hasattr(q, 'exterior')])
    def clean(g):  # valid, polygons only (GEOS overlay chokes on slivers and on lines left from a difference)
        g = g.buffer(0) if not g.is_valid else g
        ps = [q for q in parts(g) if hasattr(q, 'exterior') and q.area > 1e-12]
        return unary_union(ps) if ps else Polygon()
    def op(f, x, y):
        try: return clean(f(x, y))
        except Exception: return clean(f(clean(x), clean(y)))
    def partition(Pg, U, h, steps):
        """Pg split among the units U: each keeps its own polygon (a small one is never eaten), then they grow into the free space by steps of h at the same pace,
        so a gap is shared half and half; whatever is still free after the steps goes to the neighbour it touches most."""
        out = [None] * len(U); taken = None
        for e in sorted(range(len(U)), key=lambda i: U[i].area):   # own polygons: where two overlap, the smaller keeps it (a city inside a district)
            c = op(lambda p, q: p.intersection(q), U[e], Pg); out[e] = c if taken is None else op(lambda p, q: p.difference(q), c, taken); taken = c if taken is None else op(lambda p, q: p.union(q), taken, c)
        free = op(lambda p, q: p.difference(q), Pg, taken)
        for _ in range(steps):
            if free.is_empty or free.area < 1e-9: break
            grown = []
            for i, o in enumerate(out):
                if o is None or o.is_empty: grown.append(None); continue
                grown.append(op(lambda p, q: p.buffer(h).intersection(q), o, free))
            claimed = None
            for e in sorted(range(len(out)), key=lambda i: -(out[i].area if out[i] is not None else 0)):
                gr = grown[e]
                if gr is None or gr.is_empty: continue
                gr = gr if claimed is None else op(lambda p, q: p.difference(q), gr, claimed); claimed = gr if claimed is None else op(lambda p, q: p.union(q), claimed, gr)
                out[e] = op(lambda p, q: p.union(q), out[e], gr)
            free = op(lambda p, q: p.difference(q), free, claimed) if claimed is not None else free
        for q in parts(free):                                    # a leftover the steps did not reach goes to the neighbour it touches most
            if q.area < 1e-10: continue
            best, bl = None, -1.0
            for i, o in enumerate(out):
                if o is None or o.is_empty: continue
                L_ = q.buffer(1e-6).intersection(o.boundary).length
                if L_ > bl: best, bl = i, L_
            if best is not None: out[best] = op(lambda p, q_: p.union(q_), out[best], q)
        return out
    U1 = units(G['adm1'])
    C = fill_holes(unary_union([u.buffer(g1) for u in U1]).buffer(-g1))      # the country: the regions joined, gaps closed, no holes
    F1 = partition(C, U1, 0.02, 14)
    id1 = {a['id']: i for i, a in enumerate(G['adm1'])}
    U2 = units(G['adm2']); F2 = [None] * len(U2)
    for r in range(len(U1)):
        idx = [i for i, a in enumerate(G['adm2']) if id1.get(a['p']) == r]
        if not idx or F1[r] is None or F1[r].is_empty: continue
        for i, f in zip(idx, partition(F1[r], [U2[i] for i in idx], 0.005, 12)): F2[i] = f
    for i in range(len(F2)):
        if F2[i] is None: F2[i] = U2[i]
    outline_geom = C.boundary
    def lines_of(F): return unary_union([f.boundary for f in F if f is not None and not f.is_empty])
    tol = 1e-4
    r_in = lines_of(F1).difference(outline_geom.buffer(tol))                 # the regions' inner borders, once
    d_in = lines_of(F2).difference(outline_geom.buffer(tol)).difference(lines_of(F1).buffer(tol))   # the districts' inner borders, not where they run along a region's border
    def arrs(g):
        from shapely.ops import linemerge
        try: g = linemerge(g) if hasattr(g, 'geoms') else g
        except Exception: pass
        out = []
        for x in parts(g):
            if isinstance(x, LineString) and len(x.coords) > 1: out.append(np.asarray(x.coords))
            elif hasattr(x, 'geoms'): out += arrs(x)
        return out
    def rings_of(f):
        return [np.asarray(q.exterior.coords) for q in parts(f) if hasattr(q, 'exterior') and q.area > 0]
    R = dict(fill2=[rings_of(f) for f in F2], r_lines=arrs(r_in), d_lines=arrs(d_in), outline=[np.asarray(x.coords) for x in parts(outline_geom) if len(x.coords) > 2])
    _BORDERS[key] = R; return R


def picture(R, G, res, region, lang, k, loc, path, mode='p'):
    import render as Rn
    from render import plt, matplotlib
    from regions import NAMES, T as TT
    from hourly import NAVY, PAPER, LAND, RAIN_C, SNOW_C
    X = TX.get(lang, TX['ru']); L = TT[lang]
    fig = plt.figure(figsize=(12.8, 7.2), dpi=150); fig.patch.set_facecolor(PAPER)
    fig.patches.append(matplotlib.patches.Rectangle((0, 0.93), 1, 0.07, transform=fig.transFigure, facecolor=NAVY, edgecolor='none', zorder=-6))
    ink0 = Rn.INK; Rn.INK = '#ffffff'
    try: x = Rn._brand(fig, 0.016, 0.965, size=11)
    finally: Rn.INK = ink0
    fig.text(x + 0.014, 0.965, f"{NAMES[region][lang]} · {X['title'] if mode == 'p' else X['ttitle']}", fontsize=14, fontfamily=Rn.DISPLAY, fontweight='bold', color='#ffffff', va='center')
    d = loc[0].date() + dt.timedelta(days=k)
    fig.text(0.984, 0.965, f"{X['today'] if k == 0 else X['tomorrow']} · {L['wd'][d.weekday()]} {d:%d.%m}", fontsize=15, fontfamily=Rn.DISPLAY, fontweight='bold', color='#f0b88a', ha='right', va='center')
    box = [0.006, 0.075, 0.988, 0.85]; ax = fig.add_axes(box); ax.axis('off')
    P_ = lambda r: np.c_[R.proj(np.asarray(r)[:, 0], np.asarray(r)[:, 1])]
    rings = R.cpoly.get(region, [])
    xs = np.concatenate([r[:, 0] for r in rings]); ys = np.concatenate([r[:, 1] for r in rings])
    e0, e1, f0, f1 = xs.min(), xs.max(), ys.min(), ys.max(); px, py = (e1 - e0) * 0.02, (f1 - f0) * 0.03
    e0, e1, f0, f1 = e0 - px, e1 + px, f0 - py, f1 + py; asp = box[2] * 12.8 / (box[3] * 7.2)
    if (e1 - e0) / (f1 - f0) < asp: c_ = (e0 + e1) / 2; w_ = (f1 - f0) * asp; e0, e1 = c_ - w_ / 2, c_ + w_ / 2
    else: c_ = (f0 + f1) / 2; h_ = (e1 - e0) / asp; f0, f1 = c_ - h_ / 2, c_ + h_ / 2
    ax.set_xlim(e0, e1); ax.set_ylim(f0, f1); ax.set_aspect('equal', adjustable='box')
    PC, LC = matplotlib.collections.PolyCollection, matplotlib.collections.LineCollection
    ax.add_collection(PC([r for c__, rr in R.cpoly.items() if c__ != region for r in rr], facecolor=LAND, edgecolor='#ffffff', linewidths=1.2, zorder=1))
    # each region coloured by its chance of rain (blue) or snow (lilac); dry regions stay white
    TS = [(-30, '#2f4f9e'), (-20, '#3f78c4'), (-10, '#74a9dd'), (-3, '#b7d6ee'), (0, '#e6f1f8'), (3, '#fdeec4'), (10, '#fbd38d'), (18, '#f5a962'), (26, '#ec7a45'), (33, '#d84a32'), (40, '#a8281f')]
    def tcol(v):  # a smooth blue → white → orange → red scale by the day's mean temperature
        if not v or v[0] is None: return '#ffffff'
        t = (v[0] + v[1]) / 2 if v[1] is not None else v[0]
        if t <= TS[0][0]: return TS[0][1]
        if t >= TS[-1][0]: return TS[-1][1]
        for (t0, c0), (t1, c1) in zip(TS, TS[1:]):
            if t0 <= t <= t1:
                a_, b_ = matplotlib.colors.to_rgb(c0), matplotlib.colors.to_rgb(c1); f_ = (t - t0) / (t1 - t0)
                return matplotlib.colors.to_hex([a_[i] + (b_[i] - a_[i]) * f_ for i in range(3)])
    def col(v):
        if mode == 't': return tcol(v)
        if not v or v[2] < 30: return '#ffffff'
        cs = SNOW_C if v[3] else RAIN_C; return cs[min(3, (v[2] - 30) // 20)]
    by1 = {a['id']: a for a in res['adm1']}
    # the fill goes by DISTRICT (its own grid points): snow in the mountains of a region does not paint the whole region, the plain stays rain or dry
    try: TF = borders(P_, G, region)['fill2']
    except Exception as e: print('tiling failed:', e, flush=True); TF = [[P_(r) for r in a['r']] for a in G['adm2']]
    for a, ra, fr in zip(G['adm2'], res['adm2'], TF):
        v = ra['v'][k] if ra.get('v') and ra['v'][k] else None
        ax.add_collection(PC(fr, facecolor=col(v), edgecolor=col(v), linewidths=0.3, zorder=2))   # the fill has no borders of its own (its edge has its own colour: no seams between neighbours)
    # ONE layer of borders: the regions and the districts are first tiled (no gaps and no overlaps between neighbours), then every border is drawn once:
    # the country's outline (the thickest), the regions' borders (thinner, lighter), the districts' (the finest); no line is drawn twice
    outline = rings
    try:
        T = borders(P_, G, region)
        outline = T['outline']
        ax.add_collection(LC(T['d_lines'], colors='#c4ccd6', linewidths=0.35, zorder=3, capstyle='round'))   # districts: thin, light grey
        ax.add_collection(LC(T['r_lines'], colors='#3b4a63', linewidths=0.9, zorder=3.5, capstyle='round'))  # regions: dark, thinner than the country's
        ax.add_collection(LC(outline, colors=NAVY, linewidths=2.0, zorder=4, capstyle='round', joinstyle='round'))  # the country's outline: dark and the thickest
    except Exception as e:
        print('borders failed, the plain layers are used:', e, flush=True)
        ax.add_collection(LC([P_(r) for a in G['adm2'] for r in a['r']], colors='#a3b3c4', linewidths=0.4, alpha=0.5, zorder=3))
        ax.add_collection(LC([P_(r) for a in G['adm1'] for r in a['r']], colors='#8a9bb0', linewidths=1.0, zorder=3.5))
        ax.add_collection(LC(outline, colors=NAVY, linewidths=1.8, zorder=4))
    try:  # the inner lines (districts, regions) never stick out past the outline
        from matplotlib.patches import PathPatch
        from matplotlib.path import Path as _P2
        verts, codes = [], []
        for r_ in outline: verts += list(r_) + [r_[0]]; codes += [_P2.MOVETO] + [_P2.LINETO] * (len(r_) - 1) + [_P2.CLOSEPOLY]
        clip_ = PathPatch(_P2(verts, codes), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clip_)
        for col_ in ax.collections:
            if col_.get_zorder() in (3, 3.5): col_.set_clip_path(clip_)
    except Exception as e: print('clip failed:', e, flush=True)
    from matplotlib.path import Path as _MP
    CPATHS = []
    # a label per region: the name, the temperatures, the chance — moved apart where they would overlap
    CPATHS = [_MP(r) for r in outline]
    fig.canvas.draw(); rnd = fig.canvas.get_renderer(); placed = []
    labs = sorted(res['adm1'], key=lambda a: (0 if a['name']['ru'].startswith('Ташкентская') else 1, -len(a['name']['ru'])))  # Tashkent region first: its label goes straight up, into the free space above it
    for a in labs:
        v = a['v'][k]
        if not v: continue
        nm = a['name'].get(lang) or a['name']['ru']
        _tk = a['name']['ru'] in ('Ташкентская обл.', 'Ташкент')  # the region and the city are both "Tashkent": keep the difference
        for s0, s1 in SHORT.get(lang, []): nm = nm.replace(s0, s1)
        if _tk:
            reg_ = a['name']['ru'] != 'Ташкент'
            nm = {'ru': 'Ташкентская обл.' if reg_ else 'г. Ташкент', 'uz': 'Toshkent vil.' if reg_ else 'Toshkent sh.', 'tr': 'Taşkent ili' if reg_ else 'Taşkent şehri'}.get(lang, nm)
        t = f"{Rn.fmt_t(v[0])}…{Rn.fmt_t(v[1])}" if v[0] is not None else ''
        pr = (f"{'❄' if v[3] else '☂'} {v[2]}%") if v[2] >= 20 else X['low']
        if mode == 't': t, pr = f"{Rn.fmt_t(v[0])}…{Rn.fmt_t(v[1])}" if v[0] is not None else '', ''
        cx, cy = R.proj(*a['c'])
        sx_, sy_ = (e1 - e0), (f1 - f0)
        # the label goes OFF the map: from the region's centre outwards (up first), to the nearest free place that is outside the country
        # and clear of the other labels; a thin line joins it to its region (a dot at the centre). If nothing is free, the old place.
        cand = [(0, 0)] + [(dx * r * 0.06, dy * r * 0.06) for r in (1, 2, 3, 4, 5, 6) for dx, dy in ((0, 1), (0.7, 1), (-0.7, 1), (1, 0.4), (-1, 0.4), (1, -0.5), (-1, -0.5), (0, -1))]
        done = False
        for pas in (0, 1):  # pass 0: only places outside the country; pass 1: anywhere free
            for dx, dy in cand:
                x_, y_ = cx + dx * sx_, cy + dy * sy_
                tx = ax.text(x_, y_, f"{nm}\n{t}  {pr}".rstrip() if mode == 'p' else f"{nm}\n{t}", fontsize=7.6 if region == 'KZ' else 8.2, ha='center', va='center', color=NAVY, fontweight='bold', linespacing=1.25, zorder=8,
                             bbox=dict(boxstyle='round,pad=0.28,rounding_size=0.6', fc='#ffffffe6', ec='#c9d3de', lw=0.6))
                bb = tx.get_window_extent(rnd).expanded(1.04, 1.1)
                ok = not any(bb.overlaps(o) for o in placed) and ax.bbox.x0 <= bb.x0 and bb.x1 <= ax.bbox.x1 and ax.bbox.y0 <= bb.y0 and bb.y1 <= ax.bbox.y1
                if ok and pas == 0 and (dx or dy):
                    from matplotlib.transforms import Bbox
                    inv = ax.transData.inverted(); (X0, Y0), (X1, Y1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
                    px_, py_ = (X1 - X0) * 0.04, (Y1 - Y0) * 0.08; box_ = Bbox([[X0 - px_, Y0 - py_], [X1 + px_, Y1 + py_]])
                    ok = not any(pa.intersects_bbox(box_, filled=True) for pa in CPATHS)  # the label's whole box (a little padded) must not touch the country at all, thin tips included
                elif ok and pas == 0: ok = False  # staying on the region is the last resort
                if ok:
                    placed.append(bb); done = True
                    if dx or dy:
                        ax.plot([cx, x_], [cy, y_], color=NAVY, lw=0.8, alpha=0.7, zorder=7.8, solid_capstyle='round'); ax.plot([cx], [cy], 'o', ms=3.2, color=NAVY, zorder=7.9)
                    break
                tx.remove()
            if done: break
    # the legend under the map
    lx = 0.016
    if mode == 't':
        for j, (t0, c0) in enumerate(TS):
            fig.patches.append(matplotlib.patches.Rectangle((lx + j * 0.02, 0.028), 0.02, 0.018, transform=fig.transFigure, facecolor=c0, edgecolor='none'))
            if j % 2 == 0: fig.text(lx + j * 0.02 + 0.01, 0.017, f"{t0:+d}°".replace('+0', '0'), fontsize=7.5, color='#5b6b80', ha='center', va='center')
        fig.text(lx + len(TS) * 0.02 + 0.012, 0.037, X['tleg'], fontsize=9, color='#5b6b80', va='center')
    else:
      for cs, lab in ((RAIN_C, ''), (SNOW_C, '')):
        for j, c in enumerate(cs):
            fig.patches.append(matplotlib.patches.FancyBboxPatch((lx + j * 0.022, 0.028), 0.02, 0.018, boxstyle='round,pad=0,rounding_size=0.004', transform=fig.transFigure, facecolor=c, edgecolor='none'))
        lx += 0.1
      fig.text(lx, 0.037, f"30 · 50 · 70 · 90 %   {X['leg']}", fontsize=9, color='#5b6b80', va='center')
    fig.text(0.984, 0.037, 'ECMWF · NOAA · DWD · geoBoundaries', fontsize=8, color='#8a9bb0', ha='right', va='center')
    fig.savefig(path, dpi=150, facecolor=PAPER); plt.close(fig)
