"""Osmon · the directory of the territories of Uzbekistan for «Погода по районам» (built in GitHub Actions: Wikidata + the Copernicus DEM).

  python directory.py out
  → out/directory.json : regions (14) → their districts, the cities of regional subordination, the districts of Tashkent city.
     every entry: id, region, kind (district | city | city_district), ru, uz, lat/lon of the CHOSEN POINT (the administrative centre of a
     district; the city itself for a city), centre name ru/uz, elevation (m, Copernicus GLO-90 at that point), wikidata id, checks.
  → out/directory_report.txt : what was dropped and why (dissolved, no coordinates, outside its region, duplicates)

The rules (the owner's brief): every district and city of the right level, ids unique, the same name in two regions kept apart
(the region is part of the id and of the button), a district is never replaced by its namesake city, the centre's coordinates are checked
against the region's border (tools/geo/osmon_borders.json), and the forecast is for the centre's point — never «the whole district».
"""
import json, math, pathlib, re, sys, time, unicodedata
import requests

ROOT = pathlib.Path(__file__).resolve().parents[2]
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)', 'Accept': 'application/sparql-results+json'}
REG = [('r0', 'Андижанская', 'Andijon'), ('r1', 'Наманганская', 'Namangan'), ('r2', 'Ферганская', 'Farg‘ona'), ('r3', 'Каракалпакстан', 'Qoraqalpog‘iston'),
       ('r4', 'Хорезмская', 'Xorazm'), ('r5', 'Навоийская', 'Navoiy'), ('r6', 'Сурхандарьинская', 'Surxondaryo'), ('r7', 'Самаркандская', 'Samarqand'),
       ('r8', 'Ташкентская', 'Toshkent viloyati'), ('r9', 'Сырдарьинская', 'Sirdaryo'), ('r10', 'Джизакская', 'Jizzax'), ('r11', 'Бухарская', 'Buxoro'),
       ('r12', 'Кашкадарьинская', 'Qashqadaryo'), ('r13', 'Ташкент', 'Toshkent shahri')]
REG_RU = {'r0': 'Андижанская область', 'r1': 'Наманганская область', 'r2': 'Ферганская область', 'r3': 'Республика Каракалпакстан', 'r4': 'Хорезмская область',
          'r5': 'Навоийская область', 'r6': 'Сурхандарьинская область', 'r7': 'Самаркандская область', 'r8': 'Ташкентская область', 'r9': 'Сырдарьинская область',
          'r10': 'Джизакская область', 'r11': 'Бухарская область', 'r12': 'Кашкадарьинская область', 'r13': 'город Ташкент'}
REG_UZ = {'r0': 'Andijon viloyati', 'r1': 'Namangan viloyati', 'r2': 'Farg‘ona viloyati', 'r3': 'Qoraqalpog‘iston Respublikasi', 'r4': 'Xorazm viloyati',
          'r5': 'Navoiy viloyati', 'r6': 'Surxondaryo viloyati', 'r7': 'Samarqand viloyati', 'r8': 'Toshkent viloyati', 'r9': 'Sirdaryo viloyati',
          'r10': 'Jizzax viloyati', 'r11': 'Buxoro viloyati', 'r12': 'Qashqadaryo viloyati', 'r13': 'Toshkent shahri'}


def sparql(q):
    for k in range(5):
        r = requests.get('https://query.wikidata.org/sparql', params={'query': q}, headers=UA, timeout=180)
        if r.ok: return r.json()['results']['bindings']
        time.sleep(10 * (k + 1))
    r.raise_for_status()


V = lambda b, k: b[k]['value'] if k in b else None
QID = lambda u: u.rsplit('/', 1)[-1] if u else None


def pt(s):
    m = re.match(r'Point\(([-\d.]+) ([-\d.]+)\)', s or ''); return (float(m.group(2)), float(m.group(1))) if m else None


def fold(s): return unicodedata.normalize('NFKD', (s or '').lower()).replace('ʻ', '‘').replace("'", '‘').replace('`', '‘')


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); rep = []
    # 1. the 14 first-level territories as Wikidata items (by their Russian label)
    regs = sparql('''SELECT DISTINCT ?r ?ru WHERE { ?x wdt:P31 wd:Q2631599; wdt:P131 ?r. ?r rdfs:label ?ru FILTER(lang(?ru)="ru") }''')
    regs += [{'r': {'value': 'http://www.wikidata.org/entity/Q269'}, 'ru': {'value': 'Ташкент'}}]
    reg_q = {}
    for b in regs:
        ru = V(b, 'ru')
        for rid, key, _ in REG:
            if rid == 'r13' and ru == 'Ташкент': reg_q[QID(V(b, 'r'))] = rid
            elif rid != 'r13' and ru.startswith(key): reg_q[QID(V(b, 'r'))] = rid
    rep.append('region items: ' + ', '.join(f"{V(b, 'ru')}" for b in regs if QID(V(b, 'r')) not in reg_q)[:400] + ' ← not matched')
    rep.append(f'regions matched: {sorted(set(reg_q.values()))}')
    # 2. districts, cities, the districts of Tashkent: label ru/uz, the place it belongs to, its centre, coordinates, dissolution
    rows = sparql('''SELECT ?x ?cls ?ru ?uz ?up ?coord ?cap ?capRu ?capUz ?capCoord ?end ?pop WHERE {
        { ?x wdt:P31 wd:Q2631599 } UNION { ?x wdt:P31 ?cls. VALUES ?cls { wd:Q515 wd:Q3957 wd:Q1549591 wd:Q4374398 wd:Q2989457 } ?x wdt:P17 wd:Q265 }
        UNION { ?x wdt:P131 wd:Q269 }
        ?x wdt:P31 ?cls.
        OPTIONAL { ?x rdfs:label ?ru FILTER(lang(?ru)="ru") } OPTIONAL { ?x rdfs:label ?uz FILTER(lang(?uz)="uz") }
        OPTIONAL { ?x wdt:P131 ?up } OPTIONAL { ?x wdt:P625 ?coord } OPTIONAL { ?x wdt:P576 ?end } OPTIONAL { ?x wdt:P1082 ?pop }
        OPTIONAL { ?x wdt:P36 ?cap. ?cap wdt:P625 ?capCoord. OPTIONAL { ?cap rdfs:label ?capRu FILTER(lang(?capRu)="ru") } OPTIONAL { ?cap rdfs:label ?capUz FILTER(lang(?capUz)="uz") } } }''')
    rows += sparql('''SELECT ?x ?ru ?uz ?up ?coord ?cap ?capRu ?capUz ?capCoord ?end WHERE {
        ?x wdt:P17 wd:Q265; rdfs:label ?ru. FILTER(lang(?ru)="ru" && STRENDS(?ru, " район"))
        OPTIONAL { ?x rdfs:label ?uz FILTER(lang(?uz)="uz") } OPTIONAL { ?x wdt:P131 ?up } OPTIONAL { ?x wdt:P625 ?coord } OPTIONAL { ?x wdt:P576 ?end }
        OPTIONAL { ?x wdt:P36 ?cap. ?cap wdt:P625 ?capCoord. OPTIONAL { ?cap rdfs:label ?capRu FILTER(lang(?capRu)="ru") } OPTIONAL { ?cap rdfs:label ?capUz FILTER(lang(?capUz)="uz") } } }''')
    items = {}
    for b in rows:
        q = QID(V(b, 'x')); it = items.setdefault(q, {'q': q, 'cls': set(), 'up': set()})
        it['cls'].add(QID(V(b, 'cls'))); it['up'].add(QID(V(b, 'up')))
        for k in ('ru', 'uz', 'coord', 'cap', 'capRu', 'capUz', 'capCoord', 'end', 'pop'):
            if V(b, k) and k not in it: it[k] = V(b, k)
    # the borders of the regions, to check every point
    B = json.load(open(ROOT / 'tools/geo/osmon_borders.json'))
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    poly = {f"r{r['id']}": unary_union([Polygon(ring).buffer(0) for ring in r['r'] if len(ring) >= 3]) for r in B['regions']}
    from shapely.geometry import box
    poly['r13'] = box(69.12, 41.18, 69.45, 41.43)   # Tashkent city: osmon_borders keeps it inside the region's polygon
    def region_of(lat, lon):
        for rid in ['r13'] + [f'r{i}' for i in range(13)]:
            if poly[rid] and not poly[rid].is_empty and poly[rid].contains(Point(lon, lat)): return rid
    ents, seen = [], set()
    for it in items.values():
        cls, ups = it['cls'], {u for u in it['up'] if u}
        rid = next((reg_q[u] for u in ups if u in reg_q), None)
        ru = it.get('ru') or ''
        if 'Q269' in ups and ru.endswith(' район'): kind, rid = 'city_district', 'r13'
        elif 'Q2631599' in cls or ru.endswith(' район'): kind = 'district'
        elif cls & {'Q515', 'Q3957', 'Q1549591'} and rid: kind = 'city'        # a city whose parent is the region itself = of regional subordination
        else: continue
        if it.get('end'): rep.append(f"dissolved: {it.get('ru')} ({it['q']})"); continue
        if kind == 'district' and it.get('capCoord'): p, cen = pt(it['capCoord']), (it.get('capRu'), it.get('capUz'))
        elif it.get('coord'): p, cen = pt(it['coord']), (it.get('ru'), it.get('uz'))
        else: rep.append(f"no coordinates: {kind} {it.get('ru')} ({it['q']})"); continue
        if not rid and kind == 'district':   # the parent is not a region item (e.g. the district's own centre): the region of its point
            rid = region_of(*p)
            if rid: rep.append(f"region by the point: {it.get('ru')} → {rid}")
        if not rid: rep.append(f"no region: {kind} {it.get('ru')} ({it['q']})"); continue
        if kind == 'district' and not it.get('capCoord'): rep.append(f"district without a centre in Wikidata, its own point used: {it.get('ru')} ({it['q']})")
        P = poly.get(rid); inside = bool(P and P.buffer(0.02).contains(Point(p[1], p[0])))
        from_centre = kind != 'district' or bool(it.get('capCoord'))
        if not inside and from_centre:   # Wikidata's parent is wrong but the centre's point is right (e.g. Sharof Rashidov → Jizzakh, Zarafshan → Navoi)
            r2 = region_of(*p)
            if r2: rep.append(f"parent {rid} in Wikidata, the point lies in {r2}: {it.get('ru')} → {r2}"); rid, inside = r2, True
        if not inside: rep.append(f"outside its region ({rid}): {kind} {it.get('ru')} {p} ({it['q']}) — dropped"); continue
        key = (rid, kind, fold(it.get('ru')))
        if key in seen: rep.append(f"duplicate: {it.get('ru')} ({it['q']})"); continue
        seen.add(key)
        ents.append(dict(q=it['q'], region=rid, kind=kind, ru=it.get('ru'), uz=it.get('uz') or it.get('ru'), lat=round(p[0], 5), lon=round(p[1], 5),
                         centre_ru=cen[0], centre_uz=cen[1] or cen[0], pop=int(float(it['pop'])) if it.get('pop') else None))
    OFFICIAL = {'r0': ['Андижан', 'Ханабад'], 'r1': ['Наманган'], 'r2': ['Фергана', 'Коканд', 'Маргилан', 'Кувасай'], 'r3': ['Нукус', 'Тахиаташ'],
                'r4': ['Ургенч', 'Хива'], 'r5': ['Навои', 'Зарафшан', 'Газган'], 'r6': ['Термез'], 'r7': ['Самарканд', 'Каттакурган'],
                'r8': ['Нурафшан', 'Алмалык', 'Ангрен', 'Ахангаран', 'Бекабад', 'Чирчик', 'Янгиюль'], 'r9': ['Гулистан', 'Ширин', 'Янгиер'], 'r10': ['Джизак'],
                'r11': ['Бухара', 'Каган'], 'r12': ['Карши', 'Шахрисабз'], 'r13': []}
    ALT = {'Нурафшан': ['Нурафшан', 'Нурафшон', 'Тойтепа'], 'Ханабад': ['Ханабад', 'Ханабад (Андижанская область)'], 'Ахангаран': ['Ахангаран'], 'Кувасай': ['Кувасай'],
           'Тахиаташ': ['Тахиаташ'], 'Янгиер': ['Янгиер'], 'Ширин': ['Ширин'], 'Газган': ['Газган', 'Гозган'], 'Каттакурган': ['Каттакурган'], 'Шахрисабз': ['Шахрисабз'], 'Янгиюль': ['Янгиюль']}
    drop = [e for e in ents if e['kind'] == 'city' and e['ru'] not in OFFICIAL[e['region']]]
    for e in drop: rep.append(f"not a city of regional subordination (dropped from the list): {e['ru']} ({e['region']})")
    ents = [e for e in ents if not (e['kind'] == 'city' and e['ru'] not in OFFICIAL[e['region']])]
    have = {(e['region'], e['ru']) for e in ents if e['kind'] == 'city'}
    for rid, names in OFFICIAL.items():
        for nm in names:
            if (rid, nm) in have: continue
            labs = ' '.join(f'"{x}"@ru' for x in ALT.get(nm, [nm]))
            got = sparql(f'''SELECT ?x ?uz ?coord ?pop WHERE {{ VALUES ?l {{ {labs} }} ?x rdfs:label ?l; wdt:P17 wd:Q265; wdt:P625 ?coord.
                               OPTIONAL {{ ?x rdfs:label ?uz FILTER(lang(?uz)="uz") }} OPTIONAL {{ ?x wdt:P1082 ?pop }} }}''')
            ok = None
            for b in got:
                p_ = pt(V(b, 'coord'))
                if p_ and poly[rid].buffer(0.02).contains(Point(p_[1], p_[0])): ok = (b, p_); break
            if ok:
                b, p_ = ok; ents.append(dict(q=QID(V(b, 'x')), region=rid, kind='city', ru=nm, uz=V(b, 'uz') or nm, lat=round(p_[0], 5), lon=round(p_[1], 5), centre_ru=nm, centre_uz=V(b, 'uz') or nm,
                                             pop=int(float(V(b, 'pop'))) if V(b, 'pop') else None)); rep.append(f"official city added by name: {nm} ({rid}) {p_}")
            else: rep.append(f"MISSING official city (no point inside its region in Wikidata): {nm} ({rid})")
    FIX = [dict(q='Q1658752', region='r11', kind='city', ru='Каган', uz='Kogon', lat=39.7225, lon=64.5517, centre_ru='Каган', centre_uz='Kogon', pop=None)]
    for f in FIX:   # the hand fix replaces whatever Wikidata gave for that item
        ents = [e for e in ents if e['q'] != f['q']]; ents.append(f); rep.append(f"fixed by hand: {f['ru']} → {f['region']} ({f['lat']}, {f['lon']})")
    ents = [e for e in ents if e.get('ru')]   # an item without a Russian name is not shown
    for e in ents:   # one form for the Uzbek names of districts: «… tumani» (Wikidata has «Yakkasaroy», «Mirobod» next to «Olmazor tumani»)
        if e['kind'] in ('district', 'city_district') and e['ru'].endswith(' район') and not re.search(r'tumani$', e['uz'] or ''):
            e['uz'] = re.sub(r'\s+(tumani|tuman)$', '', (e['uz'] or e['ru']).strip()) + ' tumani'
    # 3. the elevation of every point: Copernicus GLO-90 (AWS open data)
    import rasterio
    cache = {}
    for e in ents:
        la, lo = math.floor(e['lat']), math.floor(e['lon']); tile = f'Copernicus_DSM_COG_30_N{la:02d}_00_E{lo:03d}_00_DEM'
        if tile not in cache:
            try: cache[tile] = rasterio.open(f'https://copernicus-dem-90m.s3.amazonaws.com/{tile}/{tile}.tif')
            except Exception as ex: cache[tile] = None; rep.append(f'DEM tile missing {tile}: {ex}')
        src = cache[tile]; e['elev'] = int(round(next(src.sample([(e['lon'], e['lat'])]))[0])) if src else None
    order = {r[0]: i for i, r in enumerate(REG)}; kinds = {'city': 0, 'district': 1, 'city_district': 2}
    ents.sort(key=lambda e: (order[e['region']], kinds[e['kind']], e['ru'] or ''))
    for e in ents: e['id'] = f"{e['region']}-{e['q']}"
    regions = [dict(id=r, ru=REG_RU[r], uz=REG_UZ[r], n=sum(1 for e in ents if e['region'] == r)) for r, _, _ in REG]
    json.dump(dict(source='Wikidata (CC0) + Copernicus GLO-90 DEM', built=time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), regions=regions, places=ents),
              open(out / 'directory.json', 'w'), ensure_ascii=False, indent=0)
    rep.insert(0, f"places: {len(ents)} · " + ', '.join(f"{r['id']} {r['n']}" for r in regions) + f" · kinds: {sum(e['kind'] == 'district' for e in ents)} districts, {sum(e['kind'] == 'city' for e in ents)} cities, {sum(e['kind'] == 'city_district' for e in ents)} Tashkent districts")
    open(out / 'directory_report.txt', 'w').write('\n'.join(rep)); print('\n'.join(rep[:80]))


if __name__ == '__main__':
    main()
