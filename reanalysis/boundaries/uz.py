"""The regions of Uzbekistan as polygons: prob/geo_admin.json (geoBoundaries gbOpen, CC BY 4.0, https://www.geoboundaries.org; not OpenStreetMap)."""
import json, pathlib
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCE = 'geoBoundaries gbOpen (CC BY 4.0)'


def _poly(rings):
    ps = []
    for r in rings:
        p = Polygon(r)
        if not p.is_valid: p = p.buffer(0)
        if not p.is_empty: ps.append(p)
    return unary_union(ps)


def load(path=None):
    """[{id, name{ru,uz,en}, geom (shapely)}]; ids are the file's own ids (unique); the check that no territory is duplicated or empty is in the tests."""
    g = json.loads(pathlib.Path(path or ROOT / 'prob' / 'geo_admin.json').read_text(encoding='utf-8'))['UZ']['adm1']
    return [dict(id=int(a['id']), name={k: a['name'].get(k) or a['name']['en'] for k in ('ru', 'uz', 'en')}, geom=_poly(a['r'])) for a in g]


def country(regions): return unary_union([r['geom'] for r in regions])
