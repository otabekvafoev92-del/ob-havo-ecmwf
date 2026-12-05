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
TX = {'ru': dict(title='Погода по регионам', today='Сегодня', tomorrow='Завтра', leg='Вероятность осадков за день: синий — дождь, сиреневый — снег', low='без осадков'),
      'uz': dict(title='Viloyatlar bo‘yicha ob-havo', today='Bugun', tomorrow='Ertaga', leg='Kunlik yog‘in ehtimoli: ko‘k — yomg‘ir, binafsha — qor', low='yog‘insiz'),
      'tr': dict(title='Bölgelere göre hava', today='Bugün', tomorrow='Yarın', leg='Günlük yağış olasılığı: mavi — yağmur, mor — kar', low='yağışsız')}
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
            try: picture(R, G, res, region, lang, k, loc, out / f'{region}_adm_{lang}_{k}.png')
            except Exception as e: print('admin picture failed', region, lang, k, e, flush=True)
    print('admin', region, len(res['adm1']), 'regions', len(res['adm2']), 'districts', flush=True)
    return res


_BORDERS = {}


def borders(P_, G, region, g1=0.06, g2=0.02):
    """The tiling of the regions and of the districts (shapely): each unit grown by g, overlaps given to the unit that comes first, the outer edge pulled back to the country's outline; so neighbours share
    exactly one border. Returns the fills of the districts, the lines (country outline, regions' borders, districts' borders) with no line twice, in map coordinates."""
    key = region
    if key in _BORDERS: return _BORDERS[key]
    from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString
    from shapely.ops import unary_union
    def units(L): return [unary_union([Polygon(P_(r)).buffer(0) for r in a['r']]) for a in L]
    def tile(U, g, clip_to=None):
        closed = unary_union([u.buffer(g) for u in U]).buffer(-g)
        if clip_to is not None: closed = closed.intersection(clip_to)
        E = [u.buffer(g) for u in U]; out, taken = [], None
        for e in sorted(range(len(E)), key=lambda i: -U[i].area):  # the larger first: a narrow gap goes to the large neighbour
            piece = E[e] if taken is None else E[e].difference(taken)
            taken = E[e] if taken is None else taken.union(E[e]); out.append((e, piece.intersection(closed)))
        fin = [None] * len(U)
        for e, pc in out: fin[e] = pc
        return fin, closed
    def lines_of(F):
        return unary_union([f.boundary for f in F if f is not None and not f.is_empty])
    U1 = units(G['adm1']); F1, C1 = tile(U1, g1)
    outline_geom = C1.boundary
    U2 = units(G['adm2']); F2, _ = tile(U2, g2, clip_to=C1)
    r_all = lines_of(F1); r_in = r_all.difference(outline_geom.buffer(1e-4))   # the regions' inner borders, once
    d_all = lines_of(F2).difference(outline_geom.buffer(1e-4)).difference(r_all.buffer(0.03))  # the districts' borders, not where they run along a region's border
    def arrs(g):
        out = []
        for x in ([] if g.is_empty else (list(g.geoms) if hasattr(g, 'geoms') else [g])):
            if isinstance(x, (LineString,)) and len(x.coords) > 1: out.append(np.asarray(x.coords))
            elif hasattr(x, 'geoms'): out += arrs(x)
        return out
    def rings_of(f):
        if f is None or f.is_empty: return []
        gs = list(f.geoms) if hasattr(f, 'geoms') else [f]
        return [np.asarray(q.exterior.coords) for q in gs if hasattr(q, 'exterior') and q.area > 0]
    o = outline_geom; og = list(o.geoms) if hasattr(o, 'geoms') else [o]
    R = dict(fill2=[rings_of(f) for f in F2], r_lines=arrs(r_in), d_lines=arrs(d_all), outline=[np.asarray(x.coords) for x in og if len(x.coords) > 2])
    _BORDERS[key] = R; return R


def picture(R, G, res, region, lang, k, loc, path):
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
    fig.text(x + 0.014, 0.965, f"{NAMES[region][lang]} · {X['title']}", fontsize=14, fontfamily=Rn.DISPLAY, fontweight='bold', color='#ffffff', va='center')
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
    def col(v):
        if not v or v[2] < 30: return '#ffffff'
        cs = SNOW_C if v[3] else RAIN_C; return cs[min(3, (v[2] - 30) // 20)]
    by1 = {a['id']: a for a in res['adm1']}
    # the fill goes by DISTRICT (its own grid points): snow in the mountains of a region does not paint the whole region, the plain stays rain or dry
    try: TF = borders(P_, G, region)['fill2']
    except Exception as e: print('tiling failed:', e, flush=True); TF = [[P_(r) for r in a['r']] for a in G['adm2']]
    for a, ra, fr in zip(G['adm2'], res['adm2'], TF):
        v = ra['v'][k] if ra.get('v') and ra['v'][k] else None
        ax.add_collection(PC(fr, facecolor=col(v), edgecolor='none', zorder=2))
    # ONE layer of borders: the regions and the districts are first tiled (no gaps and no overlaps between neighbours), then every border is drawn once:
    # the country's outline (the thickest), the regions' borders (thinner, lighter), the districts' (the finest); no line is drawn twice
    outline = rings
    try:
        T = borders(P_, G, region)
        outline = T['outline']
        ax.add_collection(LC(T['d_lines'], colors='#b4c1cf', linewidths=0.35, alpha=0.6, zorder=3, capstyle='round'))   # districts: the finest, the lightest
        ax.add_collection(LC(T['r_lines'], colors='#8fa1b6', linewidths=0.8, zorder=3.5, capstyle='round'))  # regions: thinner and lighter than the country's
        ax.add_collection(LC(outline, colors=NAVY, linewidths=1.6, zorder=4, capstyle='round', joinstyle='round'))  # the country's outline: a little thicker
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
        cx, cy = R.proj(*a['c'])
        sx_, sy_ = (e1 - e0), (f1 - f0)
        # the label goes OFF the map: from the region's centre outwards (up first), to the nearest free place that is outside the country
        # and clear of the other labels; a thin line joins it to its region (a dot at the centre). If nothing is free, the old place.
        cand = [(0, 0)] + [(dx * r * 0.06, dy * r * 0.06) for r in (1, 2, 3, 4, 5, 6) for dx, dy in ((0, 1), (0.7, 1), (-0.7, 1), (1, 0.4), (-1, 0.4), (1, -0.5), (-1, -0.5), (0, -1))]
        done = False
        for pas in (0, 1):  # pass 0: only places outside the country; pass 1: anywhere free
            for dx, dy in cand:
                x_, y_ = cx + dx * sx_, cy + dy * sy_
                tx = ax.text(x_, y_, f"{nm}\n{t}  {pr}", fontsize=7.6 if region == 'KZ' else 8.2, ha='center', va='center', color=NAVY, fontweight='bold', linespacing=1.25, zorder=8,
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
    for cs, lab in ((RAIN_C, ''), (SNOW_C, '')):
        for j, c in enumerate(cs):
            fig.patches.append(matplotlib.patches.FancyBboxPatch((lx + j * 0.022, 0.028), 0.02, 0.018, boxstyle='round,pad=0,rounding_size=0.004', transform=fig.transFigure, facecolor=c, edgecolor='none'))
        lx += 0.1
    fig.text(lx, 0.037, f"30 · 50 · 70 · 90 %   {X['leg']}", fontsize=9, color='#5b6b80', va='center')
    fig.text(0.984, 0.037, 'ECMWF · NOAA · DWD · geoBoundaries', fontsize=8, color='#8a9bb0', ha='right', va='center')
    fig.savefig(path, dpi=150, facecolor=PAPER); plt.close(fig)
