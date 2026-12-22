"""Osmon ob havo — ONE set of borders for every map, photo and video.

Why: the state border used to come from two sources at once (geoBoundaries for Uzbekistan, Natural Earth for the neighbours). They never
coincide, so two lines ran side by side and short stubs stuck out where one was cut. Here the geometry is made consistent ONCE:

  1. Uzbekistan's regions (geoBoundaries ADM1) are the authority. The country = the union of its regions; the same polygon clips the
     weather fields and draws the state border.
  2. The neighbours (Natural Earth admin-0) are fitted to it: whatever overlaps Uzbekistan is cut away, and the thin gaps between them
     and Uzbekistan's outline are given to the nearest neighbour. After that every shared border is the very same line.
  3. All polygons together are simplified as one coverage (shapely.coverage_simplify): shared edges stay shared, no new gaps.
  4. Three line layers, each drawn once: the state border, the internal region borders (state border removed), and the other borders of
     the neighbours (Uzbekistan's border removed).

All in WGS84 lon/lat; a consumer projects them with its own projection (the same for the field and the lines).
Build:  python3 tools/geo/osmon_geo.py   →  tools/geo/osmon_borders.json   (with a self-check: one line per border, no stubs)
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'osmon_borders.json'
TOL = 0.004          # coverage simplification, degrees (≈0.4 km: invisible on a 1920 px map of the country)
GAP = 0.12           # the widest gap between the two sources that is closed (degrees)
NB = ['KZ', 'KG', 'TJ', 'TM', 'AF', 'IR', 'CN', 'PK', 'IN', 'RU', 'AZ']
BOX = (46.0, 28.0, 86.0, 54.0)


def _poly(rings):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    ps = [Polygon(r) for r in rings if len(r) >= 4]
    return unary_union([p if p.is_valid else p.buffer(0) for p in ps])


def _parts(g):
    if g.is_empty: return []
    if g.geom_type in ('Polygon', 'LineString'): return [g]
    return [y for x in g.geoms for y in _parts(x)]


def _areal(g):
    from shapely.geometry import MultiPolygon
    ps = [p for p in _parts(g) if p.geom_type == 'Polygon' and p.area > 0]
    return ps[0] if len(ps) == 1 else MultiPolygon(ps)


def _close_slits(clean):
    """the slits between neighbouring regions (small gaps of the source, or left by simplification) would become holes in the country
    and be drawn as the state border inside Uzbekistan: each slit goes to the region that borders it most"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    UZ = unary_union([g for _, g in clean])
    filled = unary_union([Polygon(p.exterior) for p in _parts(UZ)])
    holes = [h for h in _parts(filled.difference(UZ)) if h.area < 0.02]   # a real enclave of another country is larger than any slit
    for h in holes:
        share = [(h.boundary.intersection(g.buffer(1e-6)).length, i) for i, (_, g) in enumerate(clean)]
        i = max(share)[1]; clean[i] = (clean[i][0], clean[i][1].union(h.buffer(1e-9)).buffer(0))
    clean = [(a, unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > 1e-5]) for p in _parts(g)])) for a, g in clean]
    print('closed', len(holes), 'slits between regions')
    return clean


def build():
    import shapely
    from shapely.geometry import box
    from shapely.ops import unary_union
    adm1 = json.load(open(HERE / 'sources' / 'uz_adm1_geoboundaries.json'))['adm1']
    ne = json.load(open(HERE / 'sources' / 'ne_admin0_casia.json'))['countries']
    regs = [(a, _poly(a['r'])) for a in adm1]
    # 1. the regions as a clean coverage: no overlaps (each region loses what an earlier one already has), tiny inner gaps closed
    clean, have = [], None
    for a, g in regs:
        g = g.buffer(0)
        if have is not None: g = g.difference(have)
        clean.append((a, g)); have = g if have is None else have.union(g)
    UZ = unary_union([g for _, g in clean])
    clean = _close_slits(clean); UZ = unary_union([g for _, g in clean])
    # 2. the neighbours fitted to Uzbekistan: their overlap with it is cut away; every gap between the two sources near Uzbekistan
    #    (slivers, and the bits of water the two disagree on) is split between the neighbours by nearness (Voronoi of their outlines)
    import numpy as np
    from shapely.geometry import MultiPoint
    frame = box(*BOX); ring = UZ.buffer(GAP)
    raw = [(k, _poly(ne[k]['rings']).intersection(frame).buffer(0)) for k in NB if k in ne]
    gaps = ring.difference(UZ).difference(unary_union([g for _, g in raw]))
    pts, lab = [], []
    for k, g in raw:
        edge = g.boundary.intersection(ring.buffer(0.3))
        for seg in _parts(edge) if edge.geom_type != 'GeometryCollection' else [x for x in edge.geoms if x.length]:
            for d in np.arange(0, seg.length, 0.01): q = seg.interpolate(d); pts.append((q.x, q.y)); lab.append(k)
    cells = shapely.voronoi_polygons(MultiPoint(pts), extend_to=ring.buffer(1), ordered=True)
    own = {k: [] for k, _ in raw}
    for c, k in zip(cells.geoms, lab): own[k].append(c)
    taken = UZ; nbs = []
    for k, g in raw:
        add = gaps.intersection(unary_union(own[k])) if own[k] else None
        g = (g.union(add) if add is not None else g).difference(taken).buffer(0)
        g = unary_union([p for p in _parts(g) if p.area > 1e-10])
        if not g.is_empty: nbs.append((k, g)); taken = taken.union(g)
    # 3. one coverage, simplified together
    geoms = [_areal(g) for _, g in clean] + [_areal(g) for _, g in nbs]
    simp = shapely.coverage_simplify(geoms, TOL, simplify_boundary=True)
    clean = _close_slits([(a, simp[i].buffer(0)) for i, (a, _) in enumerate(clean)])
    nbs = [(k, simp[len(clean) + i].buffer(0)) for i, (k, _) in enumerate(nbs)]
    UZ = unary_union([g for _, g in clean])
    from shapely.geometry import Polygon
    UZ = unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > 1e-5]) for p in _parts(UZ)])   # degenerate rings of the union
    nh = [(round(Polygon(r).area, 5), [round(c, 3) for c in Polygon(r).centroid.coords[0]]) for p in _parts(UZ) for r in p.interiors]; print('holes left in the country:', nh)
    # 4. the three line layers, each border once
    state = UZ.boundary
    inner = unary_union([g.boundary for _, g in clean]).difference(state.buffer(1e-7))
    # every edge once (unary_union nodes the outlines and merges the duplicates), then sorted by who lies on its two sides
    from shapely.strtree import STRtree
    noded = unary_union([g.boundary for _, g in nbs]); keepseg = []
    tree = STRtree([g for _, g in nbs]); casp = box(46, 34, 55.2, 48)
    for seg in _parts(noded) if noded.geom_type != 'GeometryCollection' else [x for x in noded.geoms if x.length]:
        m = seg.interpolate(0.5, normalized=True)
        if UZ.boundary.distance(m) < 1e-6: continue                       # Uzbekistan's border: drawn once, by the state layer
        n = sum(1 for i in tree.query(m.buffer(1e-6)) if nbs[i][1].boundary.distance(m) < 1e-6)
        if n >= 2 or casp.contains(m): keepseg.append(seg)                # a land border of two neighbours, or the Caspian shore
    other = unary_union(keepseg).difference(frame.exterior.buffer(1e-6))
    from shapely.geometry import Point
    def keep(seg, layer):
        if seg.length <= 1e-4: return False
        if layer == 'nb':   # a short neighbour edge from Uzbekistan's border back to it = a water closure between the two sources: not a border
            a, b = Point(seg.coords[0]), Point(seg.coords[-1])
            if a.distance(state) < 1e-5 and b.distance(state) < 1e-5 and seg.length < 0.4: return False
        return True
    from shapely.ops import nearest_points
    def close(seg):   # a junction a few hundred metres short of the state border (the two sources' triple points): closed onto it
        c = list(seg.coords)
        for i in (0, -1):
            q = Point(c[i]); d = q.distance(state)
            if 0 < d < 0.005: p_ = nearest_points(state, q)[0]; c.insert(0 if i == 0 else len(c), (p_.x, p_.y))
        return c
    lines = lambda g, layer='': [[[round(x, 4), round(y, 4)] for x, y in (close(s) if layer == 'nb' else s.coords)] for s in _parts(shapely.line_merge(g) if g.geom_type == 'MultiLineString' else g) if keep(s, layer)]
    rings = lambda g: [[[round(x, 4), round(y, 4)] for x, y in p.exterior.coords] for p in _parts(g)]
    data = dict(
        source='Uzbekistan regions: geoBoundaries gbOpen ADM1 (CC BY 4.0) — the authority; neighbours: Natural Earth 1:10m admin-0 (public domain), fitted to it; '
               f'one coverage simplified together ({TOL}°). WGS84 lon/lat.',
        uz=rings(UZ),
        regions=[dict(id=a['id'], name=a['name'], c=a.get('c'), r=rings(g)) for a, g in clean],
        neighbours={k: rings(g) for k, g in nbs},
        lines=dict(state=lines(state), adm1=lines(inner), neighbours=lines(other, 'nb')))
    check(data, UZ)
    json.dump(data, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('osmon_borders.json', round(OUT.stat().st_size / 1024), 'KB:', {k: len(v) for k, v in data['lines'].items()}, 'lines')


def check(data, UZ):
    """no neighbour line may run along Uzbekistan's border, and none may end near it unless it is a real border meeting it (a triple point)"""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union
    st = UZ.boundary
    allnb = [LineString(l) for l in data['lines']['neighbours']]
    def joined(e, me):   # this end meets another line: a junction, not a loose end
        q = Point(e); return any(i != me and g.distance(q) < 1e-6 for i, g in enumerate(allnb))
    bad = 0
    for me, l in enumerate(data['lines']['neighbours']):
        g = LineString(l)
        near = g.intersection(st.buffer(0.03)).length
        if near > 0.08: bad += 1; print('  ✗ a neighbour line runs along the state border:', l[0], round(near, 3), file=sys.stderr)
        for e in (l[0], l[-1]):   # a line ending NEAR the border without meeting it = a stub
            d = Point(e).distance(st)
            if 1e-4 < d < 0.08 and not joined(e, me): bad += 1; print('  ✗ a stub ends', round(d, 4), '° from the state border at', e, file=sys.stderr)
    for l in data['lines']['adm1']:
        for e in (l[0], l[-1]):
            d = Point(e).distance(st)
            if 1e-4 < d < 0.03: bad += 1; print('  ✗ a region border stops short of the state border at', e, file=sys.stderr)
    if bad: raise SystemExit(f'{bad} doubled borders')
    print('check: no doubled or stray borders')


def load():
    return json.load(open(OUT))


def draw(ax, project, uz_lw_px=1.8, adm1_lw_px=0.8, nb_lw_px=0.5, dpi=100, z=3):
    """the borders in Osmon's hierarchy. project(lon_array, lat_array) → (x_array, y_array) — the same projection as the field.
    Widths are given in pixels of the final picture (matplotlib wants points: px × 72 / dpi)."""
    import numpy as np
    d = load(); pt = 72.0 / dpi
    def L(seq, **kw):
        for l in seq:
            a = np.asarray(l); x, y = project(a[:, 0], a[:, 1]); ax.plot(x, y, solid_capstyle='round', solid_joinstyle='round', **kw)
    L(d['lines']['neighbours'], color='#b4bcc8', lw=nb_lw_px * pt, zorder=z)
    # the region borders lie ON the colour fill and stay visible on any colour: a dark grey line with a faint light edge under it
    # (one line, not two: the edge is 1 px wider in all, soft, and only lifts the line off dark blues and violets)
    import matplotlib.patheffects as pe
    L(d['lines']['adm1'], color='#2b3445', lw=adm1_lw_px * pt, alpha=1.0, zorder=z + 0.1,
      path_effects=[pe.Stroke(linewidth=(adm1_lw_px + 1.0) * pt, foreground=(1, 1, 1, 0.6)), pe.Normal()])
    L(d['lines']['state'], color='#14233a', lw=uz_lw_px * pt, zorder=z + 0.2)
    return d


if __name__ == '__main__':
    build()
