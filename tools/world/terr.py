"""The world / Europe / Asia 7-day films on the approved Osmon film engine (tools/radar/render.py): only the territory changes — the
projection, the geography (tools/world/geo/<name>.json from geo_build.py), the cities with values, the chart's region, the texts.
install(G, name) swaps these pieces into render.py's globals; everything else (classes, header, legend, chart, motion, sound, checks)
stays the engine's own, so the brand standard is the same everywhere. Asia gets an enlarged Central Asia inset."""
import json, math, pathlib
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
GEO = HERE / 'geo'
import sys; sys.path.insert(0, str(HERE)); import profiles as PR

PAGE = '#E9EFF4'                       # outside the Equal Earth outline
INK_C, GREY = '#0F2238', '#3A4E62'

# the cities that carry the model value (the rest: dots and names where there is room) — by English name in Natural Earth
VALUES = {
    # spread over the continents (the owner, 24.12.2026), Australia and New Zealand in full
    'world': ['Tashkent', 'Delhi', 'Beijing', 'Tokyo', 'Bangkok', 'Jakarta', 'Riyadh', 'Tehran', 'Novosibirsk', 'Yakutsk', 'Ulaanbaatar',
              'London', 'Moscow', 'Madrid', 'Rome', 'Reykjavík',
              'Cairo', 'Algiers', 'Dakar', 'Lagos', 'Kinshasa', 'Nairobi', 'Addis Ababa', 'Johannesburg', 'Cape Town',
              'Anchorage', 'Los Angeles', 'Chicago', 'New York', 'Mexico City', 'Nuuk', 'Honolulu', 'Toronto|CAN',
              'Bogota', 'Lima', 'São Paulo', 'Buenos Aires', 'Santiago|CHL', 'Ushuaia',
              'Sydney|AUS', 'Melbourne|AUS', 'Perth|AUS', 'Darwin|AUS', 'Brisbane|AUS', 'Canberra|AUS', 'Auckland|NZL', 'Wellington|NZL'],
    'europe': ['London', 'Paris', 'Berlin', 'Madrid', 'Lisbon', 'Rome', 'Vienna', 'Warsaw', 'Prague', 'Budapest', 'Bucharest', 'Sofia', 'Athens', 'Belgrade',
               'Kyiv', 'Minsk', 'Moscow', 'St.  Petersburg', 'Helsinki', 'Stockholm', 'Oslo', 'København', 'Amsterdam', 'Brussels', 'Dublin', 'Reykjavík',
               'Riga', 'Vilnius', 'Tallinn', 'Istanbul', 'Ankara', 'Bern', 'Zagreb', 'Chișinău', 'Kazan', 'Tbilisi', 'Baku', 'Yerevan'],
    'asia': ['Tashkent', 'Tehran', 'Baghdad', 'Riyadh', 'Ankara', 'Delhi', 'Mumbai', 'Kolkata',
             'Karachi', 'Kathmandu', 'Dhaka', 'Colombo', 'Beijing', 'Shanghai', 'Guangzhou', 'Chengdu', 'Urumqi', 'Lhasa', 'Ulaanbaatar', 'Tokyo', 'Seoul',
             'Bangkok', 'Hanoi', 'Manila', 'Jakarta', 'Singapore', 'Novosibirsk', 'Yakutsk', 'Vladivostok', 'Irkutsk', 'Norilsk', 'Dubai', 'Muscat', 'Yekaterinburg',
             'Nur-Sultan', 'Almaty'],   # Astana and Almaty lie outside the Central Asia panel: their values on the Asia map (the owner, 25.12.2026)
    # the Central Asia panel: Uzbekistan's 14 centres (always) and the neighbours' main cities (Natural Earth names)
    'ca': ['Nur-Sultan', 'Almaty', 'Shymkent', 'Aqtobe', 'Qaraghandy', 'Oral', 'Atyrau', 'Mangyshlak', 'Pavlodar', 'Semey', 'Qyzylorda', 'Oostanay',
           'Bishkek', 'Dushanbe', 'Ashgabat', 'Türkmenabat', 'Mary', 'Balkanabat', 'Kabul', 'Herat', 'Mazar-i-Sharif', 'Kandahar',
           'Osh', 'Khujand', 'Taraz', 'Turkistan', 'Jalal-Abad', 'Kunduz', 'Dashoguz'],   # the owner, 25.12.2026: the big neighbours' cities with values
    # Platform 5.0 · the Asian sections (the owner, 28.12.2026): each region's main cities carry the value
    'eurasia': ['Tashkent', 'London', 'Paris', 'Berlin', 'Madrid', 'Rome', 'Moscow', 'Istanbul', 'Tehran', 'Riyadh', 'Delhi', 'Beijing', 'Shanghai', 'Tokyo', 'Seoul',
                'Bangkok', 'Novosibirsk', 'Yakutsk', 'Vladivostok', 'Irkutsk', 'Norilsk', 'Ulaanbaatar', 'Yekaterinburg', 'Nur-Sultan', 'Lhasa', 'Urumqi', 'Kyiv', 'Cairo'],
    'south_asia': ['Delhi', 'Mumbai', 'Kolkata', 'Chennai', 'Bengaluru', 'Hyderabad', 'Ahmedabad', 'Karachi', 'Lahore', 'Islamabad', 'Kabul', 'Kandahar', 'Kathmandu',
                   'Thimphu', 'Dhaka', 'Colombo', 'Lhasa', 'Tashkent', 'Dushanbe', 'Male'],
    'west_asia': ['Ankara', 'Istanbul', 'Tehran', 'Mashhad', 'Baghdad', 'Damascus', 'Beirut', 'Amman', 'Jerusalem', 'Riyadh', 'Jeddah', 'Sanaa', 'Muscat', 'Dubai',
                  'Doha', 'Kuwait', 'Tbilisi', 'Baku', 'Yerevan', 'Cairo', 'Ashgabat', 'Tashkent', 'Kabul'],
    'east_asia': ['Beijing', 'Shanghai', 'Guangzhou', 'Chengdu', 'Wuhan', 'Xian', 'Harbin', 'Shenyang', 'Kunming', 'Hong Kong', 'Taipei', 'Seoul', 'Busan',
                  'Pyongyang', 'Tokyo', 'Osaka', 'Sapporo', 'Ulaanbaatar', 'Vladivostok', 'Lhasa', 'Lanzhou', 'Hanoi'],
    'sea_indo': ['Bangkok', 'Hanoi', 'Ho Chi Minh City', 'Phnom Penh', 'Vientiane', 'Yangon', 'Kuala Lumpur', 'Singapore', 'Jakarta', 'Surabaya', 'Medan', 'Makassar',
                 'Manila', 'Davao', 'Bandar Seri Begawan', 'Dili', 'Jayapura', 'Darwin|AUS', 'Kolkata', 'Hong Kong'],
    'me_india': ['Tashkent', 'Tehran', 'Baghdad', 'Riyadh', 'Ankara', 'Cairo', 'Dubai', 'Muscat', 'Karachi', 'Kabul', 'Delhi', 'Mumbai', 'Kolkata', 'Chennai',
                 'Dhaka', 'Colombo', 'Kathmandu', 'Sanaa', 'Damascus', 'Mashhad', 'Ashgabat', 'Lahore'],
}
OCEANS = [((-150, 8), 'TINCH OKEANI', 'ТИХИЙ ОКЕАН'), ((-38, 22), 'ATLANTIKA OKEANI', 'АТЛАНТИЧЕСКИЙ ОКЕАН'), ((80, -22), 'HIND OKEANI', 'ИНДИЙСКИЙ ОКЕАН'),
          ((140, 86), 'SHIMOLIY MUZ OKEANI', 'СЕВЕРНЫЙ ЛЕДОВИТЫЙ ОКЕАН'), ((-60, -58), 'JANUBIY OKEAN', 'ЮЖНЫЙ ОКЕАН'), ((170, 30), 'TINCH OKEANI', 'ТИХИЙ ОКЕАН')]
# names: the official Uzbek (Latin) and Russian forms where Wikidata's label is not the usual one; places to leave out (old names)
NAME_FIX = {'Almaty': ('Olmaota', 'Алматы'), 'Jalal Abad': ('Jalolobod', 'Джалал-Абад'), 'Mangyshlak': ('Oqtov', 'Актау'), 'Nur-Sultan': ('Ostona', 'Астана'),
            'Tejen': ('Tejen', 'Теджен'), 'Boldumsaz': ('Boldumsaz', 'Болдумсаз'), 'Qurghonteppa': ('Bokhtar', 'Бохтар')}
NAME_SKIP = {'Leninobod'}


def cities_of(name, g=None):
    """the territory's cities; Asia also takes the Central Asia list's cities of the five neighbours (Almaty is not in Asia's own list)"""
    g = g or geo(name); cs = list(g['cities'])
    if name == 'asia':
        have = {(round(c['lon'], 1), round(c['lat'], 1)) for c in cs}
        cs += [c for c in geo('ca')['cities'] if c['a3'] in CA6 and c['a3'] != 'UZB' and (round(c['lon'], 1), round(c['lat'], 1)) not in have]
    return cs


def snap(c):
    """a city of Uzbekistan that is also one of the 14 centres: the centre's own point, so the Asia map and the panel show the same value"""
    import render as _R
    if c.get('a3') != 'UZB': return c['lon'], c['lat']
    for k, lo, la, *_ in _R.CENTRES:
        if abs(lo - c['lon']) < 0.35 and abs(la - c['lat']) < 0.3: return lo, la
    return c['lon'], c['lat']


def pick(name, g=None):
    """the value cities as real places: «Name» or «Name|A3»; among places of that name the capital, else the largest"""
    g = g or geo(name); ids = {}
    for spec in VALUES.get(name, []):
        n, _, a3 = spec.partition('|')
        cand = [c for c in cities_of(name, g) if c['en'] == n and (not a3 or c['a3'] == a3)]
        if cand: c = max(cand, key=lambda c: (c['cap'], c['pop'])); ids[(c['en'], c['lon'], c['lat'])] = c['en']
    return ids


def clean(c, L):
    import re
    if c['en'] in NAME_FIX: return NAME_FIX[c['en']][0 if L == 'uz' else 1]
    nm = c.get(L) or c['en']; nm = re.sub(r'\s*\(.*?\)\s*$', '', nm)
    if L == 'uz': nm = nm.replace('ʻ', '‘').replace("'", '‘').replace(' shahri', '').replace(' Turkmaniston', '')
    return nm.strip()


CA_UZ_VALUES = {'tc', 'to', 'si', 'ji', 'sa', 'fe', 'na', 'an', 'qa', 'su', 'bu', 'nv', 'xo', 'qq'}   # the panel: all 14 Uzbek centres with a value (the owner, 25.12.2026)
CA6 = {'UZB', 'KAZ', 'KGZ', 'TJK', 'TKM', 'AFG'}
ALT = {}   # a label's name in the other language (the same layout in UZ and RU)

# the panel's 14 Uzbek centres: placed by hand like an atlas (offset of the label from the dot, alignment), fixed for the whole film;
# the neighbours' cities are placed automatically around them (the owner, 25.12.2026)
CA_PLACE = {'qq': (10, 0, 'left'), 'xo': (10, 0, 'left'), 'bu': (-10, 0, 'right'), 'nv': (-8, -14, 'right'), 'sa': (0, 17, 'center'),
            'ji': (10, 4, 'left'), 'si': (-10, 3, 'right'), 'tc': (-6, -17, 'right'), 'to': (-10, 2, 'right'), 'na': (0, -18, 'center'),
            'an': (10, 0, 'left'), 'fe': (8, 14, 'left'), 'qa': (-10, 4, 'right'), 'su': (10, 0, 'left')}

CA_CNAME = {'KAZ': [(70.6, 45.3)], 'KGZ': [(74.35, 41.74), (74.6, 41.2), (73.9, 42.1)], 'TKM': [(59.7, 39.25)]}   # the panel's country names, where its frame shows them


def in_panel(c):
    x0, y0, x1, y1 = prof('ca')['core']; return x0 <= c['lon'] <= x1 and y0 <= c['lat'] <= y1
MINPOP_PLAIN = {'world': 2e6, 'europe': 3e5, 'asia': 1.5e6, 'ca': 6e4, 'eurasia': 3e6, 'south_asia': 1e6, 'west_asia': 5e5, 'east_asia': 1.5e6, 'sea_indo': 5e5, 'me_india': 1.5e6}     # plain city labels: capitals above this, other cities above 3×
MAX_PLAIN = {'world': 36, 'europe': 70, 'asia': 55, 'ca': 70, 'eurasia': 50, 'south_asia': 50, 'west_asia': 50, 'east_asia': 50, 'sea_indo': 50, 'me_india': 50}
SHORT = {'China': ('Xitoy', 'Китай'), 'United States of America': ('AQSH', 'США'), 'Russia': ('Rossiya', 'Россия'), 'United Kingdom': ('Buyuk Britaniya', 'Великобритания'),
         'Democratic Republic of the Congo': ('KDR', 'ДР Конго'), 'Central African Republic': ('MAR', 'ЦАР'), 'South Korea': ('Janubiy Koreya', 'Южная Корея'),
         'North Korea': ('KXDR', 'КНДР'), 'Bosnia and Herz.': ('Bosniya va Gersegovina', 'Босния и Герцеговина'), 'United Arab Emirates': ('BAA', 'ОАЭ')}
CA_INSET = dict(rect=(1150, 128, 758, 672))   # Asia: the enlarged Central Asia — a panel on the right (px on the 1920×1080 frame)


def prof(name): return PR.PROFILES[name]


def geo(name): return json.load(open(GEO / f'{name}.json'))


def make_map(G, name, rect=None):
    """a Map like the engine's: .p() .s .X0 .Y1 .ext; the territory's core fitted into the band between the panels (or into rect)"""
    from pyproj import Transformer
    pr = prof(name); W, H = G['W'], G['H']

    class M_:
        pass
    M = M_(); M.tr = Transformer.from_crs('EPSG:4326', pr['proj'], always_xy=True)
    M.p = lambda lon, lat: M.tr.transform(lon, lat)
    c0, c1, c2, c3 = pr['core']; t = np.linspace(0, 1, 200)
    edge = np.r_[np.c_[c0 + (c2 - c0) * t, np.full_like(t, c1)], np.c_[np.full_like(t, c2), c1 + (c3 - c1) * t],
                 np.c_[c2 - (c2 - c0) * t, np.full_like(t, c3)], np.c_[np.full_like(t, c0), c3 - (c3 - c1) * t]]
    xs, ys = M.p(edge[:, 0], edge[:, 1]); xs, ys = np.asarray(xs), np.asarray(ys)
    if rect is None: x0, y0, ww, hh = pr.get('fit') or (12, G['HDR_H'] + 10, W - 24, G['FOOT_Y'] - G['HDR_H'] - 20)
    else: x0, y0, ww, hh = rect
    M.s = max((xs.max() - xs.min()) / ww, (ys.max() - ys.min()) / hh)
    cx, cy = (xs.max() + xs.min()) / 2, (ys.max() + ys.min()) / 2
    M.X0 = cx - (x0 + ww / 2) * M.s; M.Y1 = cy + (y0 + hh / 2) * M.s
    M.ext = (M.X0, M.X0 + W * M.s, M.Y1 - H * M.s, M.Y1)
    M.px = lambda lon, lat: ((np.asarray(M.p(lon, lat)[0]) - M.X0) / M.s, (M.Y1 - np.asarray(M.p(lon, lat)[1])) / M.s)
    M.name = name; M.rect = rect
    return M


def _poly_patch(M, poly, **kw):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MP
    verts, codes = [], []
    for ring in poly:
        r = np.asarray(ring)
        if len(r) < 3: continue
        x, y = M.p(r[:, 0], r[:, 1]); verts += list(zip(x, y)); codes += [MP.MOVETO] + [MP.LINETO] * (len(r) - 2) + [MP.CLOSEPOLY]
    return PathPatch(MP(verts, codes), **kw) if verts else None


def _globe(M, ax, G, **kw):
    """the Equal Earth outline (the edge of the world) as a patch"""
    from matplotlib.patches import Polygon
    t = np.linspace(-90, 90, 400)
    lo = np.r_[np.full_like(t, -180), np.full_like(t, 180)[::-1]]; la = np.r_[t, t[::-1]]
    x, y = M.p(lo, la); return Polygon(np.c_[x, y], closed=True, **kw)


def base(G, M, name):
    """sea, land, lakes — drawn once"""
    g = geo(name); f, ax = G['fig_ax'](M, False)
    world = name == 'world'
    bg = PAGE if world else G['SEA']
    f.patch.set_facecolor(bg); ax.patch.set_facecolor(bg)
    if world: ax.add_patch(_globe(M, ax, G, fc=G['SEA'], ec='none', zorder=0.5))
    for c in g['countries']:
        for poly in c['poly']:
            p = _poly_patch(M, poly, facecolor=G['LAND'], edgecolor='none', zorder=1)
            if p: ax.add_patch(p)
    lakes = g['lakes']
    if name == 'ca':   # Central Asia: the Osmon water layer (the Aral Sea as it is now, the Caspian), as in the Uzbekistan films
        W_ = json.load(open(HERE.parent / 'radar' / 'layers_uz.json'))['water']
        lakes = [p for w in W_ for p in (w['coordinates'] if w['type'] == 'MultiPolygon' else [w['coordinates']])]
    for poly in lakes:
        p = _poly_patch(M, poly, facecolor=G['SEA'], edgecolor='#C6D8E6', lw=0.5, zorder=1.1)
        if p: ax.add_patch(p)
    return G['grab'](f)[..., :3]


def relief(G, M, name):
    """gentle hillshade on hills and mountains only, on the frame's pixel grid"""
    from matplotlib.colors import LightSource
    from scipy.ndimage import map_coordinates
    W, H = G['W'], G['H']; d = np.load(GEO / f'{name}_dem.npz'); lon, lat, Z = d['lon'], d['lat'], d['z'].astype(np.float32)
    dx = (lon[1] - lon[0]) * 111e3
    hs = LightSource(azdeg=315, altdeg=45).hillshade(Z, vert_exag=6.0 if name in ('world', 'asia') else 3.0, dx=dx, dy=dx)
    gx, gy = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    lo, la = M.tr.transform(M.X0 + gx.ravel() * M.s, M.Y1 - gy.ravel() * M.s, direction='INVERSE')
    lo, la = np.asarray(lo), np.asarray(la); ok = np.isfinite(lo) & np.isfinite(la)
    ii = np.where(ok, (la - lat[0]) / (lat[1] - lat[0]), -1); jj = np.where(ok, (lo - lon[0]) / (lon[1] - lon[0]), -1)
    h_ = map_coordinates(hs, [ii, jj], order=1, cval=0.71).reshape(H, W); z_ = map_coordinates(Z, [ii, jj], order=1, cval=0).reshape(H, W)
    mt = np.clip((z_ - 500) / 1200, 0, 1); sh = np.clip((0.71 - h_) * 0.5, 0, 0.17) * mt; hl = np.clip((h_ - 0.71) * 0.35, 0, 0.09) * mt
    a = np.maximum(sh, hl); rgb = np.where((hl > sh)[..., None], 255, 0)
    return np.dstack([rgb * np.ones(3), a * 255]).astype(np.uint8)


def land_mask(name, lon, lat):
    """the grid nodes on land inside the territory's visible core (the chart's mean)"""
    from shapely import contains_xy
    from shapely.geometry import shape
    from shapely.ops import unary_union
    from shapely.geometry import Polygon, MultiPolygon, box
    g = geo(name); c = prof(name)['core']; cont = prof(name).get('cont')
    polys = [Polygon(p[0], p[1:]) for co in g['countries'] if cont is None or co.get('cont') == cont for p in co['poly'] if len(p[0]) >= 4]
    U = unary_union(polys).intersection(box(*c))
    LO, LA = np.meshgrid(lon, lat); return contains_xy(U, LO, LA)


def _place(G, ax, M, pts, boxes, want_values, halo, lw_line=1.2):
    """the engine's label placement (no overlaps; a leader line when a label had to move); returns the value-pill positions"""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    import matplotlib.patheffects as pe
    W, H = G['W'], G['H']; R = M.rect; vpos = {}
    lim = (R[0] + 4, R[1] + 4, R[0] + R[2] - 4, R[1] + R[3] - 4) if R else (8, G['HDR_H'] + 6, W - 8, G['FOOT_Y'] - 6)
    ME = [None]   # the label's own dot does not count against it
    def over(b): return sum(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1])) for o in boxes
                            if not (ME[0] and abs((o[0] + o[2]) / 2 - ME[0][0]) < 0.5 and abs((o[1] + o[3]) / 2 - ME[0][1]) < 0.5)) + \
        (1e5 if b[1] < lim[1] or b[3] > lim[3] or b[0] < lim[0] or b[2] > lim[2] else 0)
    segs = []   # the leader lines drawn so far
    def _x(a, b, c, d):   # do segments ab and cd cross
        o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0
    def _thru(a, b, o):   # does segment ab pass through box o
        for t in np.linspace(0.08, 0.92, 12):
            x_, y_ = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            if o[0] < x_ < o[2] and o[1] < y_ < o[3]: return True
        return False
    def leader(px, py, b):
        ex = min(max(px, b[0]), b[2]); ey = min(max(py, b[1]), b[3]); return (px, py), (ex, ey)
    def line_bad(px, py, b, dx, dy):
        if abs(dx) + abs(dy) <= 26: return False
        a, e = leader(px, py, b)
        return any(_x(a, e, s0, s1) for s0, s1 in segs) or any(_thru(a, e, o) for o in boxes if not (o[0] - 6 <= px <= o[2] + 6 and o[1] - 6 <= py <= o[3] + 6))
    PAD = 4 if R else 0
    def hit(b): return over(b) > 0
    must = [(px, py) for _, _, _, px, py, kind, _, _ in pts if kind != 'city']
    dens = lambda p_: sum(1 for qx, qy in must if math.hypot(qx - p_[3], qy - p_[4]) < 90)
    pts = sorted(pts, key=lambda p_: (not (R and p_[6] in CA_PLACE), p_[5] == 'city', p_[5] not in ('value',), -dens(p_)))   # the hand-placed centres first, so the others go round them
    n_dots = len(boxes)
    for nm, x, y, px, py, kind, key, fs in pts:
        mine = kind == 'value'; ME[0] = (px, py)
        # a crowded label moves OUT of its cluster (away from the neighbours within 120 px), so leader lines fan out instead of crossing
        nb = [(qx, qy) for qx, qy in must if 0 < math.hypot(qx - px, qy - py) < 120]
        ox, oy = (px - sum(q[0] for q in nb) / len(nb), py - sum(q[1] for q in nb) / len(nb)) if nb else (0.0, 0.0)
        uzc = key in CA_UZ_VALUES; bare = bool(R) and uzc and not nm   # a gold dot with only its value next to it
        wt = ('bold' if uzc else 'medium' if kind != 'city' else 'normal') if R else ('bold' if kind in ('value', 'centre', 'cap') else 'semibold')
        fp = FontProperties(family='Inter', weight=wt, size=fs)
        ta_ = TextPath((0, 0), nm, prop=fp).get_extents().width * 100 / 72 if nm else 0.0; th_ = fs * 100 / 72 * 0.78
        tw_ = max(ta_, TextPath((0, 0), ALT.get(key, nm), prop=fp).get_extents().width * 100 / 72) if nm else 0.0   # the wider of the two languages: the same layout in UZ and RU
        if not nm: ta_ = 0.0
        vw = ((74 if want_values == 'mm' else 54) if (mine and want_values) else 0)
        best = None; cands = []
        if bare and not (mine and want_values): continue   # no value in this film (cloud): the gold dot alone (drawn below with the others)
        if R and key in CA_PLACE and not bare:   # by hand (Tashkent in the panel)
            dx, dy, ha = CA_PLACE[key]; w_ = tw_ + vw; x0 = px + dx - (w_ if ha == 'right' else w_ / 2 if ha == 'center' else 0); yc = py + dy
            best = (dx, dy, x0, yc, (x0 - 2, yc - th_ / 2 - 2, x0 + w_ + 3, yc + th_ / 2 + 2), ha)
        for k_ in ([] if best else (1.0, 1.7, 2.5, 3.4, 4.3, 5.4, 6.6)):   # a crowded label moves out along a leader line (Fergana valley, the Benelux)
            dirs = [(9, 0, 'left'), (-9, 0, 'right'), (0, -14, 'center'), (0, 14, 'center'), (8, -12, 'left'), (8, 12, 'left'), (-8, -12, 'right'), (-8, 12, 'right'),
                    (14, -6, 'left'), (14, 6, 'left'), (-14, -6, 'right'), (-14, 6, 'right')]
            if k_ > 1 and (ox or oy): dirs.sort(key=lambda d: -(d[0] * ox + d[1] * oy) / (math.hypot(d[0], d[1]) * math.hypot(ox, oy) + 1e-9))
            for dx, dy, ha in dirs:
                if k_ > 1 and dy == 0: continue
                if k_ == 1 and abs(dx) == 14: continue
                if k_ > 1.7 and kind == 'city': continue
                dx, dy = dx * k_, dy * k_; w_ = tw_ + vw; x0 = px + dx - (w_ if ha == 'right' else w_ / 2 if ha == 'center' else 0); yc = py + dy
                b = (x0 - 2 - PAD, yc - th_ / 2 - 2 - PAD, x0 + w_ + 3 + PAD, yc + th_ / 2 + 2 + PAD); bad = line_bad(px, py, b, dx, dy)
                cands.append((over(b) + (5e4 if bad else 0), (dx, dy, x0, yc, b, ha)))
                if not hit(b) and not bad: best = cands[-1][1]; break
            if best: break
        if best is None:
            if kind == 'city': continue
            best = min(cands, key=lambda c: c[0])[1]
        dx, dy, x0, yc, b, ha = best; boxes.append(b); x0 += (tw_ - ta_) if ha == 'right' else (tw_ - ta_) / 2 if ha == 'center' else 0; tw_ = ta_
        if abs(dx) + abs(dy) > 26: segs.append(leader(px, py, b))
        if kind == 'cap': ax.plot(x, y, 's', ms=4.6, mfc='#14233A', mec='white', mew=1.0, zorder=5.6)
        elif R and uzc: ax.plot(x, y, 'o', ms=9.5 if key == 'tc' else 7.5, mfc=G['GOLD'], mec='#0B1A2C', mew=1.3, zorder=6)   # Uzbekistan's centres: gold (25.12.2026)
        elif kind in ('value', 'centre'): ax.plot(x, y, 'o', ms=7 if kind == 'value' else 6.5, mfc='#D7263D', mec='white', mew=1.6, zorder=6)
        else: ax.plot(x, y, 'o', ms=4.2, mfc='#5A6B7C', mec='white', mew=1.0, zorder=5)
        if abs(dx) + abs(dy) > 26:
            ex = min(max(px, b[0]), b[2]); ey = min(max(py, b[1]), b[3]); d_ = max(1e-6, math.hypot(ex - px, ey - py))
            sx, sy = px + (ex - px) * 5 / d_, py + (ey - py) * 5 / d_
            ax.plot([M.X0 + sx * M.s, M.X0 + ex * M.s], [M.Y1 - sy * M.s, M.Y1 - ey * M.s], color=INK_C, lw=lw_line, zorder=5.5, path_effects=[pe.withStroke(linewidth=3, foreground='white')])
        if nm: ax.text(M.X0 + x0 * M.s, M.Y1 - yc * M.s, nm, fontproperties=fp, color=(INK_C if (uzc or not R) else '#33475C') if kind != 'city' else GREY, path_effects=halo, zorder=7, ha='left', va='center')
        if mine and want_values: vpos[key] = (int(x0 + tw_ + 6), int(yc)) if nm else (int(x0), int(yc))
    # the gold dots of the centres that carry no value in this film (cloud)
    for nm, x, y, px, py, kind, key, fs in pts:
        if R and key in CA_UZ_VALUES and not nm and not (kind == 'value' and want_values): ax.plot(x, y, 'o', ms=7.5, mfc=G['GOLD'], mec='#0B1A2C', mew=1.3, zorder=6)
    return vpos


def overlay(G, M, name, L, want_values=False):
    """borders (Uzbekistan in gold), country and sea names, the cities; once per language"""
    import matplotlib.patheffects as pe
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    g = geo(name); pr = prof(name); W, H = G['W'], G['H']
    f, ax = G['fig_ax'](M, True); R = M.rect
    if R:   # an inset draws only inside its rectangle
        from matplotlib.patches import Rectangle
        clip = Rectangle((M.X0 + R[0] * M.s, M.Y1 - (R[1] + R[3]) * M.s), R[2] * M.s, R[3] * M.s, transform=ax.transData)
    else: clip = None
    def keep(a):
        if clip is not None: a.set_clip_path(clip)
        return a
    lw = 0.55 if name == 'world' else 0.7
    for c in g['countries']:
        if c['a3'] in ('UZB', 'KAB', 'ESB', 'WSB'): continue   # Baikonur and the Cyprus bases are leased areas, not borders on a weather map
        for poly in c['poly']:
            p = _poly_patch(M, poly[:1], facecolor='none', edgecolor='#4A5E72', lw=lw, zorder=3)   # outer rings only (no lake holes)
            if p: keep(ax.add_patch(p))
    for c in g['countries']:   # Uzbekistan: gold with a thin dark edge
        if c['a3'] != 'UZB': continue
        for poly in c['poly']:
            for e_, w_ in (('#0B1A2C', 3.4 if name != 'world' else 2.4), (G['GOLD'], 2.2 if name != 'world' else 1.5)):
                p = _poly_patch(M, poly[:1], facecolor='none', edgecolor=e_, lw=w_, zorder=3.3)
                if p: keep(ax.add_patch(p))
    if name == 'world': keep(ax.add_patch(_globe(M, ax, G, fc='none', ec='#8AA0B4', lw=1.0, zorder=3.4)))
    halo = [pe.withStroke(linewidth=3.5, foreground='white')]
    li = L
    boxes = []
    IR = G['INSET'].rect if (R is None and G.get('INSET') is not None) else None     # the main map leaves the inset's place free
    if IR: boxes.append((IR[0] - 8, IR[1] - 8, IR[0] + IR[2] + 8, IR[1] + IR[3] + 8))
    lim_ok = lambda px, py: (R[0] + 6 < px < R[0] + R[2] - 6 and R[1] + 6 < py < R[1] + R[3] - 6) if R else \
        (10 < px < W - 10 and G['HDR_H'] + 8 < py < G['FOOT_Y'] - 8 and not (IR and IR[0] - 10 < px < IR[0] + IR[2] + 10 and IR[1] - 10 < py < IR[1] + IR[3] + 10))
    # the cities: value cities first, then capitals, then the rest by population
    VID = pick(name, g); isv = lambda c: (c['en'], c['lon'], c['lat']) in VID; pts = []; seen = set()
    cont = pr.get('cont'); A3C = {c['a3']: c.get('cont') for c in g['countries']}; CAREA = {c['a3']: c['area'] for c in g['countries']}
    inside = lambda a3: cont is None or A3C.get(a3) == cont or (cont == 'Europe' and a3 in ('TUR', 'GEO', 'ARM', 'AZE', 'CYP', 'KAZ'))
    cities = cities_of(name, g)
    if name == 'ca':
        cc = json.load(open(GEO / 'ca_cities.json'))['cities']
        cities += [dict(lon=c['lon'], lat=c['lat'], cap=False, wd=True, pop=c['pop'], a3=c['a3'], en=c['en'] or '', uz=c['uz'] or c['en'] or c['ru'], ru=c['ru'] or c['en'])
                   for c in cc if c['pop'] >= 50000]
    centres = [(k, lo, la, uz, ru) for k, lo, la, uz, ru, *_ in G['UZ_CENTRES']] if name in ('ca',) else []
    for k, lo, la, uz, ru in centres:
        x, y = M.p(lo, la); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
        kk = ('value' if want_values else 'centre') if k in CA_UZ_VALUES else 'centre'
        nm_ = (uz if L == 'uz' else ru) if k == 'tc' else ''   # the owner, 25.12.2026 18:49: only Tashkent is named; the others a gold dot and the value
        pts.append((nm_, x, y, px, py, kk, k, 13.5)); seen.add((lo, la)); ALT[k] = (ru if L == 'uz' else uz) if k == 'tc' else ''
    nplain = [0]
    order = sorted(cities, key=lambda c: (not isv(c), c.get('wd', False), not c['cap'], -c['pop']))
    for c in order:
        if c['en'] in NAME_SKIP: continue
        if name == 'ca' and c['a3'] == 'UZB': continue          # Uzbekistan: its 14 centres above
        if not inside(c['a3']) and not isv(c): continue
        key = (round(c['lon'], 1), round(c['lat'], 1))
        if any(abs(c['lon'] - a_) < 0.25 and abs(c['lat'] - b_) < 0.2 for a_, b_ in seen): continue   # one label per place (Natural Earth and Wikidata)
        x, y = M.p(*snap(c)); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
        if not lim_ok(px, py): continue
        if name == 'ca' and c['a3'] not in CA6: continue                                        # the panel: Uzbekistan and its five neighbours only
        if name == 'asia' and c['a3'] in CA6 and c['a3'] != 'UZB' and not isv(c) and in_panel(c): continue   # their cities inside the panel's area are in the panel
        must_cap = c['cap'] and name not in ('world',) and not (name in ('asia', 'me_india', 'eurasia') and CAREA.get(c['a3'], 99) < 3)   # every capital is named (a leader line when crowded);
        # in Asia not the capitals of the smallest countries (the Levant, the Gulf: the owner, 25.12.2026 — «оптимизировать подписи на Ближнем Востоке»)
        if not isv(c) and not must_cap and not (c['cap'] and c['pop'] >= MINPOP_PLAIN[name]) and c['pop'] < 3 * MINPOP_PLAIN[name]: continue
        if not isv(c) and not must_cap:
            if nplain[0] >= MAX_PLAIN[name]: continue
            nplain[0] += 1
        seen.add((c['lon'], c['lat'])); kind = 'value' if (isv(c) and want_values is True) else 'centre' if isv(c) else 'cap' if must_cap else 'city'
        fs = 14.5 if kind in ('value', 'centre') else 12.5 if kind == 'cap' else (12 if c['cap'] else 11)
        if name == 'world' and kind == 'cap': fs = 11
        if name == 'ca': fs = 12 if kind in ('value', 'centre') else 11.5 if kind == 'cap' else 10.5
        nm = clean(c, li); ALT[c['en']] = clean(c, 'ru' if li == 'uz' else 'uz')
        pts.append((nm, x, y, px, py, kind, c['en'], fs))
    # dots reserve their place before any label
    dr = 10 if name == 'ca' else 5   # the panel: a label keeps clear of every other city's dot
    for _, _, _, px, py, kind, _, _ in pts: boxes.append((px - dr, py - dr, px + dr, py + dr))
    # country names: the big ones (by area), large and quiet; then the seas
    for c in sorted(g['countries'], key=lambda c: -c['area']):
        if (c['lx'] is None and not (name == 'ca' and c['a3'] in CA_CNAME)) or c['area'] < pr.get('min_area', {'world': 60, 'europe': 4, 'asia': 25, 'ca': 2}.get(name, 3 if name != 'eurasia' else 20)): continue
        if name == 'ca' and c['a3'] == 'UZB': continue
        if not inside(c['a3']): continue
        nm = (SHORT[c['en']][0 if li == 'uz' else 1] if c['en'] in SHORT else (c[li] or c['en'])).upper(); fs = {'world': 10.5, 'europe': 12, 'asia': 12, 'ca': 13}.get(name, 12)
        fp = FontProperties(family='Inter', weight='bold', size=fs); w_ = TextPath((0, 0), nm, prop=fp).get_extents().width * 100 / 72 / 2 + 3; h_ = fs * 0.75
        ok = None
        for lx, ly in (CA_CNAME.get(c['a3'], [(c['lx'], c['ly'])]) if name == 'ca' else [(c['lx'], c['ly'])]):   # the panel: a few places to try
            x, y = M.p(lx, ly); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
            b = (px - w_, py - h_, px + w_, py + h_)
            if not (lim_ok(px, py) and lim_ok(b[0], b[1]) and lim_ok(b[2], b[3])): continue
            if any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes): continue
            ok = (x, y, b); break
        if ok is None: continue
        x, y, b = ok; boxes.append(b); keep(ax.text(x, y, nm, fontproperties=fp, color='#4A5E72', alpha=0.85, ha='center', va='center', zorder=4,
                                      path_effects=[pe.withStroke(linewidth=3, foreground='white', alpha=0.75)]))
    cb = pr['core']
    if name == 'world':   # the five oceans (the Pacific twice), large and quiet
        for (lo, la), uz, ru in OCEANS:
            x, y = M.p(lo, la); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s; nm = uz if L == 'uz' else ru
            fp = FontProperties(family='Inter', style='italic', weight='semibold', size=12.5); w_ = TextPath((0, 0), nm, prop=fp).get_extents().width * 100 / 72 / 2 + 3
            boxes.append((px - w_, py - 10, px + w_, py + 10))
            ax.text(x, y, nm, fontproperties=fp, color='#3E6E92', ha='center', va='center', zorder=4, path_effects=[pe.withStroke(linewidth=3, foreground='white', alpha=0.6)])
    for s_ in sorted(g['seas'], key=lambda s: s['rank']):
        if name == 'world' and s_['cla'] == 'ocean': continue
        if not (cb[0] <= s_['lon'] <= cb[2] and cb[1] <= s_['lat'] <= cb[3]): continue
        x, y = M.p(s_['lon'], s_['lat']); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
        if not lim_ok(px, py): continue
        if not s_.get(li) or (li == 'uz' and s_[li] == s_['en']): continue   # no English names on the map
        nm = s_[li]; fs = 12 if s_['cla'] == 'ocean' else 10
        fp = FontProperties(family='Inter', style='italic', weight='medium', size=fs); w_ = TextPath((0, 0), nm, prop=fp).get_extents().width * 100 / 72 / 2 + 3
        b = (px - w_, py - fs * 0.75, px + w_, py + fs * 0.75)
        if any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes): continue
        boxes.append(b); keep(ax.text(x, y, nm, fontproperties=fp, color='#4F7896', ha='center', va='center', zorder=4))
    vpos = _place(G, ax, M, pts, boxes, want_values, halo)
    for a in list(ax.texts) + list(ax.lines): keep(a)
    return G['grab'](f), vpos


def install(G, name):
    """swap the territory into the engine (render.py's globals)"""
    pr = prof(name)
    G['TERR'] = name
    G['UZ_CENTRES'] = G['CENTRES']
    for L in ('uz', 'ru'):
        X = G['T'][L]; X['terr'][name] = pr['name'][L]
        X['temp'] = 'Havo harorati' if L == 'uz' else 'Температура воздуха'
        X['chart_t'] = (f"O‘rtacha harorat — {pr['region']['uz']} bo‘yicha, °C" if L == 'uz' else f"Средняя температура по {pr['region']['ru']}, °C")
        X['chart_p'] = (f"O‘rtacha yog‘in — {pr['region']['uz']} bo‘yicha, mm (ko‘k — yomg‘ir, pushti — ho‘l qor, binafsha — qor)" if L == 'uz'
                        else f"Средние осадки по {pr['region']['ru']}, мм (синий — дождь, розовый — мокрый снег, фиолетовый — снег)")
        X['chart_c'] = (f"O‘rtacha bulutlilik — {pr['region']['uz']} bo‘yicha, %" if L == 'uz' else f"Средняя облачность по {pr['region']['ru']}, %")
        X['vals'] = 'Raqamlar — shaharlardagi model qiymatlari' if L == 'uz' else 'Цифры — модельные значения в городах'
        X['note'] = 'Sonli model prognozi' if L == 'uz' else 'Численный модельный прогноз'
    G['PER']['7d'] = dict(dt=6, n=28, hold=30 / 27, full=True)   # 168 h, 32 s
    G['TEMP_RANGE'] = (-60, 50)                               # the world's extremes stay readable (open ends beyond)
    G['CLASS_LINES'] = name != 'world'
    G['ZOOM'] = 1 if name == 'world' else 2
    Gm = make_map(G, name); G['Map'] = lambda: Gm
    inset = None
    if name == 'asia':
        Mi = make_map(G, 'ca', CA_INSET['rect']); inset = Mi
    G['INSET'] = inset

    def base_layer(M):
        b = base(G, M, name)
        if inset is not None:
            bi = base(G, inset, 'ca'); x, y, w, h = inset.rect; b[y:y + h, x:x + w] = bi[y:y + h, x:x + w]
        return b
    def relief_layer(M):
        r = relief(G, M, name)
        if inset is not None:
            ri = relief(G, inset, 'ca'); x, y, w, h = inset.rect; r[y:y + h, x:x + w] = ri[y:y + h, x:x + w]
        return r
    def overlay_layer(M, L, want_values=False):
        im, vpos = overlay(G, M, name, L, want_values)
        if inset is not None:
            x, y, w, h = inset.rect
            ii, vi = overlay(G, inset, 'ca', L, want_values); im[y:y + h, x:x + w] = ii[y:y + h, x:x + w]
            im = frame_inset(G, im, inset.rect, L); vpos.update({'ca:' + k: v for k, v in vi.items()})
        return (im, vpos) if want_values else im
    G['base_layer'], G['relief_layer'], G['overlay_layer'] = base_layer, relief_layer, overlay_layer
    G['uz_mask'] = lambda lon, lat: land_mask(name, lon, lat)
    # the value cities (and, in Asia, the inset's Uzbek centres) with their positions for the model values
    g = geo(name); VID = pick(name, g)
    C = []
    for c in cities_of(name, g):
        if (c['en'], c['lon'], c['lat']) in VID: C.append((c['en'], *snap(c), c['uz'], c['ru']))   # Tashkent: the centre's own point (= the panel's value)
    if inset is not None:
        C += [('ca:' + k, lo, la, uz, ru) for k, lo, la, uz, ru, *_ in G['UZ_CENTRES'] if k in CA_UZ_VALUES]
        gc = geo('ca'); VC = pick('ca', gc)
        for c in gc['cities']:   # the neighbours' main cities in the Central Asia panel
            if (c['en'], c['lon'], c['lat']) in VC: C.append(('ca:' + c['en'], c['lon'], c['lat'], c['uz'], c['ru']))
    G['CENTRES'] = C


def frame_inset(G, im, rect, L):
    """the inset's white frame, its title chip"""
    import cairocffi as cairo
    x, y, w, h = rect; W, H = G['W'], G['H']
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(S)
    c.set_source_rgba(1, 1, 1, 1); c.set_line_width(5); c.rectangle(x, y, w, h); c.stroke()
    c.set_source_rgba(0.06, 0.13, 0.22, 1); c.set_line_width(1.2); c.rectangle(x - 2.5, y - 2.5, w + 5, h + 5); c.stroke()
    t = 'MARKAZIY OSIYO' if L == 'uz' else 'ЦЕНТРАЛЬНАЯ АЗИЯ'
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15); tw = c.text_extents(t)[4]
    c.rectangle(x + 8, y + 8, tw + 20, 26); c.set_source_rgba(0.06, 0.13, 0.22, 0.92); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(x + 18, y + 27); c.show_text(t)
    S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(H, W, 4); a = np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]])
    al = a[..., 3:4].astype(np.float32) / 255; ia = im[..., 3:4].astype(np.float32) / 255
    # straight-alpha overlay (im) under premultiplied frame (a)
    rgb = a[..., :3].astype(np.float32) + im[..., :3].astype(np.float32) * ia * (1 - al); oa = al + ia * (1 - al)
    out = np.zeros_like(im); m = oa[..., 0] > 0
    out[..., :3][m] = (rgb[m] / oa[m]).clip(0, 255).astype(np.uint8); out[..., 3] = (oa[..., 0] * 255).astype(np.uint8)
    return out
