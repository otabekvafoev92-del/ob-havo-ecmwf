"""join the films built in parallel, one language each (tools/mountains/mountains.py --langs uz / --langs ru, from the same --data):
the films, credits.md, and one mountains.json whose per-language parts (comment, voice) hold both languages.
    python merge_out.py OUT DIR_UZ DIR_RU"""
import json, pathlib, shutil, sys

out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); dirs = [pathlib.Path(d) for d in sys.argv[2:]]
J = None
for d in dirs:
    for f in d.glob('*.mp4'): shutil.copy2(f, out / f.name)
    j = json.load(open(d / 'mountains.json'))
    if J is None: J = j; shutil.copy2(d / 'credits.md', out / 'credits.md'); continue
    assert j['today'] == J['today'] and j['run'] == J['run'], 'the languages were built from different data'
    for k in ('comment', 'voice'): J.setdefault(k, {}).update(j.get(k) or {})
json.dump(J, open(out / 'mountains.json', 'w'), ensure_ascii=False, indent=1)
print('merged', sorted(p.name for p in out.glob('*.mp4')))
