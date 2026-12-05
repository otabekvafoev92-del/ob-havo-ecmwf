"""A finished result is kept as a file and handed out as is: it is not recalculated per user. Writes are atomic."""
import json, os, pathlib


def path(root, key): return pathlib.Path(root) / f'{key}.json'


def put(root, key, obj):
    p = path(root, key); p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_name('.' + p.name + '.part')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(tmp, p); return p


def get(root, key):
    p = path(root, key)
    try: return json.loads(p.read_text(encoding='utf-8'))
    except Exception: return None
