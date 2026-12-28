"""OSMON · Atmosfera tahlili — the narration by ElevenLabs (the owner's subscription; key: the secret ELEVENLABS_API_KEY).
  python3 tools/synoptic/voice.py DATADIR CACHEDIR → DATADIR/voice/<lang>_<scene>.mp3, DATADIR/voice/cost.json
UZ: Akmal (the owner's choice, 27.12.2026); RU: a candidate (Dmitry — Deep & Calm) until the owner approves one. Model eleven_v4.
A line whose text did not change is taken from the cache, not generated again. Characters are counted (≈ the credits spent)."""
import hashlib, json, os, pathlib, shutil, sys, time
import requests
VOICE = {'uz': os.environ.get('ELEVENLABS_VOICE_ID_UZ') or 'lfURk3CpW1Pit4p2rQoL', 'ru': os.environ.get('ELEVENLABS_VOICE_ID_RU') or 'KrWwFGoOIldlVWe5U0rQ'}
MODEL = os.environ.get('ELEVENLABS_MODEL_ID') or 'eleven_v4'
LIMIT = int(os.environ.get('ELEVENLABS_MONTHLY_CHARS') or 0)   # an optional monthly ceiling (characters); 0 = not set


def main():
    d = pathlib.Path(sys.argv[1]); cache = pathlib.Path(sys.argv[2]); cache.mkdir(parents=True, exist_ok=True); (d / 'voice').mkdir(exist_ok=True)
    S = json.load(open(d / 'script.json'))['scenes']; key = os.environ.get('ELEVENLABS_API_KEY', ''); used = 0; cached = 0; fails = []
    for lang in (os.environ.get('OSMON_LANGS') or 'uz,ru').split(','):
        for s in S:
            text = s[lang].replace('‘', 'ʻ').replace('’', 'ʼ') if lang == 'uz' else s[lang]
            h = hashlib.sha1(f'{VOICE[lang]}|{MODEL}|{text}'.encode()).hexdigest()[:16]; c = cache / f'{h}.mp3'; o = d / 'voice' / f"{lang}_{s['id']}.mp3"
            if c.exists(): shutil.copy(c, o); cached += len(text); continue
            for k in range(3):
                try:
                    r = requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE[lang]}?output_format=mp3_44100_128', timeout=120,
                                      headers={'xi-api-key': key, 'Content-Type': 'application/json'},
                                      json=dict(text='[calm, measured] ' + text, model_id=MODEL, voice_settings=dict(stability=0.6, similarity_boost=0.8, style=0.0, speed=0.95)))
                    if r.status_code == 200 and len(r.content) > 2000: c.write_bytes(r.content); shutil.copy(c, o); used += len(text); break
                    print(lang, s['id'], r.status_code, r.text[:160], flush=True)
                    if r.status_code in (400, 401, 402, 403): break
                except Exception as e: print(lang, s['id'], e, flush=True)
                time.sleep(3 * (k + 1))
            else: fails.append(f"{lang}_{s['id']}")
            if not o.exists(): fails.append(f"{lang}_{s['id']}")
    chars = {lang: sum(len(s[lang]) for s in S) for lang in ('uz', 'ru')}
    json.dump(dict(model=MODEL, voices=VOICE, chars=chars, generated_chars=used, cached_chars=cached, failed=sorted(set(fails)), limit=LIMIT), open(d / 'voice' / 'cost.json', 'w'))
    print('voice: characters uz', chars['uz'], 'ru', chars['ru'], '· generated', used, '· cached', cached, '· failed', sorted(set(fails)))


if __name__ == '__main__':
    main()
