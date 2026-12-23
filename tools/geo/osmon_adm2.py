"""Osmon ob havo — districts, settlements and main roads of Uzbekistan, consistent with the shared borders (osmon_geo.py).

  · districts: geoBoundaries gbOpen ADM2 (OCHA ROCCA, CC BY 3.0 IGO) FITTED to the regions of osmon_borders.json: each district is clipped to its
    region, the slivers between the sources go to the district that borders them most — so a district line ends exactly on the region line, and
    the region and state lines stay the ones of osmon_borders (never drawn twice);
  · names: GeoNames (CC BY 4.0) — Uzbek Latin as published, Russian from the Cyrillic alternate names (or the Russian Latin form, transliterated);
  · settlements: GeoNames populated places (district centres always, others by population);
  · roads: OpenStreetMap (© OpenStreetMap contributors, ODbL) motorway/trunk/primary/secondary, simplified.

  python osmon_adm2.py SRC_DIR   (SRC_DIR = the branch geo-src: UZB_ADM2.geojson, UZ_admin.tsv, UZ_places.tsv, UZ_roads.json)
  → tools/geo/osmon_districts.json, osmon_places.json, osmon_roads.json
"""
import csv, json, re, sys, pathlib
import shapely
from shapely.geometry import shape, Point, Polygon, LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); import osmon_geo as G
csv.field_size_limit(10 ** 9)
UZL = set('ўқғҳЎҚҒҲ')


def ru_from_latin(s):
    """the Russian Latin of GeoNames (BGN/PCGN: «Muynakskiy Rayon») back to Cyrillic («Муйнакский район»)"""
    s = s.replace('Rayon', 'район').replace('Tumani', 'район')
    s = s.replace('‘', '').replace('`', '').replace('ʻ', '')
    rules = [('shch', 'щ'), ('Shch', 'Щ'), ('kh', 'х'), ('Kh', 'Х'), ('zh', 'ж'), ('Zh', 'Ж'), ('ts', 'ц'), ('Ts', 'Ц'), ('ch', 'ч'), ('Ch', 'Ч'), ('sh', 'ш'), ('Sh', 'Ш'),
             ('yu', 'ю'), ('Yu', 'Ю'), ('ya', 'я'), ('Ya', 'Я'), ('ye', 'е'), ('Ye', 'Е'), ('yo', 'ё'), ('Yo', 'Ё'), ('iy', 'ий'), ('yy', 'ый'), ('ay', 'ай'), ('oy', 'ой'),
             ('uy', 'уй'), ('ey', 'ей'), ('gh', 'г'), ("'", 'ь')]
    s = re.sub(r'(?<=[bvgdzklmnprstfhcqx])y(?=[bvgdzklmnprstfhcqx])', 'ы', s)   # «Kyzyl» → «Кызыл» (y between consonants, before the digraphs go)
    for a, b in rules: s = s.replace(a, b)
    s = re.sub(r'(?<=[бвгджзклмнпрстфхцчшщ])y(?=[бвгджзклмнпрстфхцчшщ\s]|$)', 'ы', s)
    tr = str.maketrans('abvgdezijklmnoprstufhyqxcwABVGDEZIJKLMNOPRSTUFHYQXCW', 'абвгдезийклмнопрстуфхйкхквАБВГДЕЗИЙКЛМНОПРСТУФХЙКХКВ')
    return s.translate(tr)


def lat_of(cyr):
    tr = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo', 'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p',
          'р': 'r', 'с': 's', 'т': 't', 'у': 'u', 'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch', 'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'}
    return ''.join(tr.get(c, c) for c in cyr.lower())


def ru_name(alt, latin, english=''):
    """the Russian name: among the Cyrillic alternates (no Uzbek letters, no Kyrgyz/Kazakh district words) the one closest to the Russian/English
    Latin form; the Uzbek Cyrillic «-он» loses to «-ан»"""
    import difflib
    al = [a for a in alt.split(',') if a]
    cyr = [a for a in al if re.fullmatch(r"[А-Яа-яЁё\- ]+", a) and not (set(a) & UZL) and not re.search(r' [а-яё]', a) and not re.search(r'(району|ауданы|тумани|туман|ского|Шахри)$', a)]
    if cyr:
        lat = [x.lower() for x in al if re.fullmatch(r"[A-Za-z\- ]+", x)] + [latin.lower(), english.lower()]
        def score(c):
            L = lat_of(c); best = max(difflib.SequenceMatcher(None, L, x).ratio() for x in lat if x)
            pen = 0.15 if c.endswith('он') and any(o.endswith('ан') and o[:-2] == c[:-2] for o in cyr) else 0
            return best - pen + (0.05 if 'район' in c else 0) + 0.002 * len(c)   # a tie → the fuller form («Ташкент», not «Ташкен»)
        return max(cyr, key=score)
    rus = [a for a in al if re.search(r'(skiy|skaya|Rayon)\b', a)]
    return ru_from_latin(rus[0] if rus else latin)


def uz_name(name, alt):
    c = [a for a in [name] + alt.split(',') if re.search(r"[‘ʻ’']", a or '') and re.fullmatch(r"[A-Za-z‘ʻ’' \-]+", a or '') and not re.search(r'(skiy|skaya|Rayon|ˈ)', a)]
    s = (c[0] if c else name).replace("ʻ", '‘').replace("’", '‘').replace("'", '‘').replace('`', '‘')
    return s.replace(' Tumani', ' tumani')


# official names for the units Wikidata does not place inside their polygon (checked by hand, 23.12.2026)
OVERRIDE = {
    'Bektemir': ('Bektemir tumani', 'Бектемирский район'), 'Sergeli': ('Sergeli tumani', 'Сергелийский район'), 'Chilanzar': ('Chilonzor tumani', 'Чиланзарский район'),
    'Uchtepa': ('Uchtepa tumani', 'Учтепинский район'), 'Yakkasaray': ('Yakkasaroy tumani', 'Яккасарайский район'), 'Almazar': ('Olmazor tumani', 'Алмазарский район'),
    'Shaykhantokhur': ('Shayxontohur tumani', 'Шайхантахурский район'), 'Yunusabad': ('Yunusobod tumani', 'Юнусабадский район'), 'Yashnobod': ('Yashnobod tumani', 'Яшнабадский район'),
    'Mirabad': ('Mirobod tumani', 'Мирабадский район'), 'Mirzo Ulugbek': ('Mirzo Ulug‘bek tumani', 'Мирзо-Улугбекский район'), 'Tashkent': ('Toshkent tumani', 'Ташкентский район'),
    'Navoi city': ('Navoiy shahri', 'г. Навои'), 'Nukus city': ('Nukus shahri', 'г. Нукус'), 'Urgench city': ('Urganch shahri', 'г. Ургенч'), 'Zarafshan city': ('Zarafshon shahri', 'г. Зарафшан'),
    'Termez city': ('Termiz shahri', 'г. Термез'), 'Dzhizak city': ('Jizzax shahri', 'г. Джизак'), 'Yangiyer city': ('Yangiyer shahri', 'г. Янгиер'), 'Kuvasay city': ('Quvasoy shahri', 'г. Кувасай'),
    'Almalik city': ('Olmaliq shahri', 'г. Алмалык'), 'Akhangaran city': ('Ohangaron shahri', 'г. Ахангаран'), 'Yangiyul city': ('Yangiyo‘l shahri', 'г. Янгиюль'), 'Angren city': ('Angren shahri', 'г. Ангрен'),
    'Chirchik city': ('Chirchiq shahri', 'г. Чирчик'), 'Khanabad city': ('Xonobod shahri', 'г. Ханабад'), 'Ramitan': ('Romitan tumani', 'Ромитанский район'), 'Kagan': ('Kogon tumani', 'Каганский район'),
    'Pakhtachi': ('Paxtachi tumani', 'Пахтачийский район'), 'Vabkent': ('Vobkent tumani', 'Вабкентский район'), 'Karmana': ('Karmana tumani', 'Карманинский район'), 'Khiva': ('Xiva tumani', 'Хивинский район'),
    'Shumanay': ('Shumanay tumani', 'Шуманайский район'), 'Sharof Rashidov': ('Sharof Rashidov tumani', 'Шараф-Рашидовский район'), 'Kushtepa': ('Qo‘shtepa tumani', 'Куштепинский район'),
    'Kuva': ('Quva tumani', 'Кувинский район'),
}


def tidy_uz(s):
    s = s.replace('ʻ', '‘').replace('ʼ', '’').replace('`', '‘')
    s = s.replace('ŭ', 'o‘').replace('Ŭ', 'O‘').replace(' Shahri', ' shahri').replace('gh', 'g‘').replace('kh', 'x').replace('Kh', 'X')   # official Uzbek Latin has no gh/kh
    return s


def wikidata(src2):
    import difflib
    p = src2 / 'places_wd.json'
    if not p.exists(): return [], []
    B = json.load(open(p))['results']['bindings']; D, C = {}, {}
    for b in B:
        cls = b['cls']['value'].rsplit('/', 1)[-1]; x = b['x']['value']
        if not b['coord']['value'].startswith('Point('): continue
        lon, lat = map(float, b['coord']['value'][6:-1].split())
        rec = dict(id=x, uz=(b.get('uz') or {}).get('value'), ru=(b.get('ru') or {}).get('value'), en=(b.get('en') or {}).get('value'), pop=int(float((b.get('pop') or {}).get('value', 0) or 0)))
        tgt = D if cls == 'Q2631599' else C
        r = tgt.setdefault(x, dict(rec, pts=[])); r['pts'].append(Point(lon, lat))
    return list(D.values()), list(C.values())


def best_name(cands, key):
    import difflib
    k = key.lower().replace(' city', '')
    return max(cands, key=lambda c: max(difflib.SequenceMatcher(None, k, (c.get('en') or '').lower().replace(' district', '')).ratio(),
                                        difflib.SequenceMatcher(None, k, (c.get('uz') or '').lower().replace(' tumani', '')).ratio()))


def main(src, src2=None):
    src = pathlib.Path(src); B = G.load()
    WD_D, WD_C = wikidata(pathlib.Path(src2)) if src2 else ([], [])
    regs = [(r['id'], unary_union([Polygon(x) for x in r['r']]).buffer(0)) for r in B['regions']]
    # the districts and their GeoNames names (the GeoNames ADM2 point lies inside its district)
    adm = [r for r in csv.reader(open(src / 'UZ_admin.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE) if r[7] == 'ADM2']
    D = [(f['properties']['shapeName'], shape(f['geometry']).buffer(0)) for f in json.load(open(src / 'UZB_ADM2.geojson'))['features']]
    out = []
    for nm, g in D:
        rid = max(regs, key=lambda r: r[1].intersection(g).area)[0]
        pts = [a for a in adm if g.contains(Point(float(a[5]), float(a[4])))]
        a = min(pts, key=lambda a: g.centroid.distance(Point(float(a[5]), float(a[4])))) if pts else None
        name = {'uz': uz_name(a[1], a[3]) if a else nm, 'ru': ru_name(a[3], a[2]) if a else ru_from_latin(nm)}
        if not name['uz'].lower().endswith(('tumani', 'shahri', 'shahar')) and 'city' not in nm: name['uz'] += ' tumani'
        if 'city' in nm: name = {'uz': nm.replace(' city', '') + ' shahri', 'ru': 'г. ' + ru_from_latin(nm.replace(' city', ''))}
        # the official names (Wikidata): a district item, or for a city a city item, lying inside this polygon
        pool = [c for c in (WD_C if 'city' in nm else WD_D) if c.get('uz') and c.get('ru') and any(g.contains(pt) for pt in c['pts'])]
        if pool:
            w = best_name(pool, nm)
            if 'city' in nm: name = {'uz': w['uz'].replace('shahri', '').strip() + ' shahri', 'ru': 'г. ' + w['ru'].replace('г. ', '')}
            else: name = {'uz': w['uz'], 'ru': w['ru']}
            src_name = 'wikidata'
        else: src_name = 'geonames'
        if nm in OVERRIDE: name = dict(zip(('uz', 'ru'), OVERRIDE[nm])); src_name = 'checked'
        name['uz'] = tidy_uz(name['uz'])
        if 'city' not in nm and not name['uz'].endswith(('tumani', 'shahri')): name['uz'] += ' tumani'
        out.append(dict(src=nm, region=rid, name=name, geom=g, names_from=src_name))
    # fitted to the regions: clipped, slivers to the neighbour with the longest shared edge
    for rid, R in regs:
        mine = sorted([d for d in out if d['region'] == rid], key=lambda d: d['geom'].area)   # small districts (cities) keep their shape
        taken = None
        for d in mine:
            g = d['geom'].intersection(R).buffer(0)
            if taken is not None: g = g.difference(taken).buffer(0)    # no overlap between two districts: one line, not two
            d['geom'] = g; taken = g if taken is None else taken.union(g)
        gaps = R.difference(unary_union([d['geom'] for d in mine]))
        for piece in G._parts(gaps):
            if piece.area < 1e-9: continue
            best = max(mine, key=lambda d: piece.boundary.intersection(d['geom'].buffer(1e-6)).length) if mine else None
            if best: best['geom'] = best['geom'].union(piece).buffer(0)
    out = [d for d in out if d['geom'].area > 1e-6]
    region_lines = unary_union([R.boundary for _, R in regs])
    inner = unary_union([d['geom'].boundary for d in out]).difference(region_lines.buffer(1e-6))
    inner = shapely.line_merge(inner) if inner.geom_type == 'MultiLineString' else inner
    lines = [[[round(x, 4), round(y, 4)] for x, y in s.simplify(0.002).coords] for s in G._parts(inner) if s.length > 0.005]
    # the settlements
    P = list(csv.reader(open(src / 'UZ_places.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE)); places = []
    tree = STRtree([d['geom'] for d in out])
    for r in P:
        pop = int(r[14] or 0); kind = r[7]
        if not (kind in ('PPLC', 'PPLA', 'PPLA2') or pop >= 3000): continue
        pt = Point(float(r[5]), float(r[4])); hit = [i for i in tree.query(pt) if out[i]['geom'].contains(pt)]
        if not hit: continue
        if kind != 'PPLC' and pt.distance(Point(69.279, 41.311)) < 0.13: continue   # the districts of Tashkent city are districts, not towns
        nm2 = {'uz': uz_name(r[1], r[3]), 'ru': ru_name(r[3], r[2], r[1])}
        near = [c for c in WD_C if c.get('uz') and c.get('ru') and min(pt.distance(q) for q in c['pts']) < 0.03]
        if near:
            import difflib
            w = best_name(near, r[2]); sim = max(difflib.SequenceMatcher(None, r[2].lower(), (w.get('en') or '').lower()).ratio(), difflib.SequenceMatcher(None, nm2['uz'].lower(), w['uz'].lower()).ratio())
            if sim > 0.6: nm2 = {'uz': w['uz'], 'ru': w['ru']}
        if r[1].startswith('Novyy Turtkul') or nm2['ru'] == 'Новый Турткуль': nm2 = {'uz': 'To‘rtko‘l', 'ru': 'Турткуль'}
        if 'Dzhalyal' in r[1] or 'Dzhalal' in r[1]: nm2 = {'uz': 'Jalaquduq', 'ru': 'Джалакудук'}
        nm2 = {k: re.sub(r'\s*\(.*?\)', '', v) if v else v for k, v in nm2.items()}   # «Yangibozor (Yangibozor)» → «Yangibozor»
        nm2['uz'] = tidy_uz(nm2['uz']).replace(' shahri', '').replace(' tumani', '') if nm2['uz'] else nm2['uz']
        nm2['ru'] = nm2['ru'].replace('ский городской округ', '').replace(' район', '') if nm2['ru'] else nm2['ru']
        places.append(dict(name=nm2, lat=round(float(r[4]), 4), lon=round(float(r[5]), 4), pop=pop,
                           kind={'PPLC': 'capital', 'PPLA': 'region_centre', 'PPLA2': 'district_centre'}.get(kind, 'town'), district=int(hit[0]), elev=int(r[16] or 0) if (r[16] or '').lstrip('-').isdigit() else None))
    places.sort(key=lambda p: -p['pop'])
    # the roads, simplified
    R = json.load(open(src / 'UZ_roads.json'))['roads']; uz = unary_union([g for _, g in regs]).buffer(0.02)
    rank = {'motorway': 0, 'trunk': 0, 'primary': 1, 'secondary': 2}; roads = []
    for r in R:
        if len(r['c']) < 2: continue
        ln = LineString(r['c']).simplify(0.0015)
        if ln.length < 0.004 or not uz.intersects(ln): continue
        roads.append(dict(r=rank.get(r['h'], 2), c=[[round(x, 4), round(y, 4)] for x, y in ln.coords]))
    # write
    ring = lambda g: [[[round(x, 4), round(y, 4)] for x, y in p.exterior.simplify(0.002).coords] for p in G._parts(g) if p.geom_type == 'Polygon']
    json.dump(dict(source='Districts: geoBoundaries gbOpen ADM2 (OCHA ROCCA, CC BY 3.0 IGO), fitted to osmon_borders regions; names: GeoNames (CC BY 4.0)',
                   districts=[dict(id=i, region=d['region'], name=d['name'], src=d['src'], names_from=d['names_from'], c=[round(d['geom'].representative_point().x, 4), round(d['geom'].representative_point().y, 4)], r=ring(d['geom']))
                              for i, d in enumerate(out)], lines=lines), open(HERE / 'osmon_districts.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(dict(source='GeoNames (CC BY 4.0)', places=places), open(HERE / 'osmon_places.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(dict(source='© OpenStreetMap contributors (ODbL)', roads=roads), open(HERE / 'osmon_roads.json', 'w'), separators=(',', ':'))
    print(len(out), 'districts,', len(lines), 'district lines,', len(places), 'places,', len(roads), 'roads')
    from collections import Counter
    print('names:', Counter(d['names_from'] for d in out))
    for d in out[:12]: print(' ', d['src'], '→', d['name'])
    for p in places[:12]: print(' ', p['name'], p['kind'], p['pop'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
