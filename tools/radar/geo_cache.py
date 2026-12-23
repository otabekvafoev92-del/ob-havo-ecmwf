"""Osmon Weather Radar · the cached map layers of a territory (built once, kept in the repo; never per frame or per user).

  python3 tools/radar/geo_cache.py /path/to/natural-earth-geojson
  → tools/radar/layers_uz.json : seas and big lakes (Natural Earth 1:50m ocean, 1:10m lakes; public domain) clipped to the box,
                                 the big foreign cities near Uzbekistan (Natural Earth populated places)
The borders themselves come from the one Osmon border set (tools/geo/osmon_borders.json); Uzbekistan's cities from tools/geo/osmon_places.json."""
import json, sys
from pathlib import Path
from shapely.geometry import shape, box, mapping
from shapely import make_valid

HERE = Path(__file__).resolve().parent
BOX = (44.0, 30.0, 86.0, 52.0)
NAMES = {'Ashgabat': ('Ashxobod', 'Ашхабад'), 'Dushanbe': ('Dushanbe', 'Душанбе'), 'Bishkek': ('Bishkek', 'Бишкек'), 'Almaty': ('Olmaota', 'Алматы'),
         'Shymkent': ('Chimkent', 'Шымкент'), 'Taraz': ('Taroz', 'Тараз'), 'Osh': ('O‘sh', 'Ош'), 'Khujand': ('Xo‘jand', 'Худжанд'),
         'Mazar-i-Sharif': ('Mozori Sharif', 'Мазари-Шариф'), 'Kashgar': ('Qashqar', 'Кашгар'), 'Mashhad': ('Mashhad', 'Мешхед'),
         'Turkmenabat': ('Turkmanobod', 'Туркменабад'), 'Dashoguz': ('Doshhovuz', 'Дашогуз'), 'Kyzylorda': ('Qizilo‘rda', 'Кызылорда'),
         'Kabul': ('Kobul', 'Кабул'), 'Aqtau': ('Oqtov', 'Актау'), 'Turkistan': ('Turkiston', 'Туркестан')}


def main(src):
    src = Path(src); B = box(*BOX); water = []
    for f, keep in (('ne_50m_ocean.geojson', lambda p: True), ('ne_10m_lakes.geojson', lambda p: (p.get('scalerank') or 9) <= 4)):
        for ft in json.load(open(src / f))['features']:
            if not keep(ft['properties']): continue
            g = make_valid(shape(ft['geometry'])).intersection(B).simplify(0.01)
            if not g.is_empty and g.area > 0.02: water.append(mapping(g))
    cities = []
    for ft in json.load(open(src / 'ne_10m_populated_places_simple.geojson'))['features']:
        p = ft['properties']
        if p['name'] in NAMES and p.get('adm0_a3') != 'UZB' and BOX[0] <= p['longitude'] <= BOX[2] and BOX[1] <= p['latitude'] <= BOX[3]:
            uz, ru = NAMES[p['name']]; cities.append(dict(uz=uz, ru=ru, lon=round(p['longitude'], 3), lat=round(p['latitude'], 3), cap=p['featurecla'] == 'Admin-0 capital'))
    json.dump(dict(source='Natural Earth (public domain): 1:50m ocean, 1:10m lakes, populated places', box=BOX, water=water, cities=cities),
              open(HERE / 'layers_uz.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(water), 'water shapes,', len(cities), 'foreign cities')


if __name__ == '__main__':
    main(sys.argv[1])
