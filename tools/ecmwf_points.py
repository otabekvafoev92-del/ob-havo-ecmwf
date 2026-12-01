"""Point forecasts from our own ECMWF IFS HRES streams (branch "points", points.json; streams/*) — the replacement of Open-Meteo's hourly forecast.
hourly(lat, lon) → {'time': [...local ISO...], 'temperature_2m': [...], ...} with Open-Meteo's field names, 168 hours from today's local midnight."""
import json, math, os, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
_cache = {}


def _load():
    if 'd' not in _cache:
        p = pathlib.Path(os.environ.get('PT_JSON') or ROOT / 'pt' / 'points.json')
        if not p.exists(): raise RuntimeError(f'no point forecasts at {p}: run the "Points" workflows first')
        _cache['d'] = json.loads(p.read_text())
    return _cache['d']


def hourly(lat, lon, max_deg=0.25):
    d = _load(); best = None
    for pid, m in d.get('where', {}).items():
        k = math.hypot(m['lat'] - lat, (m['lon'] - lon) * math.cos(math.radians(lat)))
        if best is None or k < best[0]: best = (k, pid)
    if best is None or best[0] > max_deg: raise RuntimeError(f'no stream point near {lat},{lon}')
    return d['points'][best[1]]
