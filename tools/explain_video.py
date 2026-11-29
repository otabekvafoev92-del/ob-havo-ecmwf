"""30-second explainers (tools/explain_topics.json → tools/explain_scene.html), vertical 9:16, uz and ru.
The Russian one is voiced (Piper, voice ru_RU-dmitri-medium, its dataset CC0; PIPER_MODEL = the .onnx path) and each slide lasts as long
as its sentence; the Uzbek one has the text on screen. Light, upbeat music (tools/music.py make_bright), quieter under the voice.
Usage: python3 tools/explain_video.py OUTDIR [topic_id|auto] [uz,ru]
  auto: the day's topic (the list in order, round and round) → OUTDIR/explain_<lang>.mp4, OUTDIR/explain.json"""
import base64, io, json, os, pathlib, re, subprocess, sys, tempfile, shutil, wave, datetime as dt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
TAG = {'uz': 'Ob-havo nima uchun shunday? · 30 soniya', 'ru': 'Почему погода такая? · 30 секунд'}
MORE = {'uz': 'Kundalik prognoz — kanalda va botda', 'ru': 'Ежедневный прогноз — в канале и боте'}
SR = 44100


def qr(url):
    import qrcode
    b = io.BytesIO(); qrcode.make(url, border=1, box_size=12).save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


def plural(n, one, few, many):
    n = abs(int(n)); return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def speakable(t):
    """Numbers, degrees, km and % into words the voice reads well."""
    from num2words import num2words
    w = lambda n: num2words(int(n), lang='ru')
    t = t.replace('Эль-Ниньо', 'Эль Ниньо').replace('«', '').replace('»', '').replace('—', ',').replace('…', '.')
    # names the voice reads badly: spelled the way they sound
    for a, b in (('ECMWF', 'Европейского центра прогнозов'), ('MET Norway', 'Норвежской метеослужбы'), ('Open-Meteo', 'Опен Метео'), ('Copernicus', 'Коперникус'),
                 ('NOAA', 'американской службы погоды'), ('(горы)', ''), ('Osmon', 'Осмон')):
        t = t.replace(a, b)
    # stress the voice gets wrong: these words are given as phonemes (Piper reads [[ … ]] as they are)
    STRESS = {'Чимган': 'tʃʲimɡˈan', 'Чимгана': 'tʃʲimɡˈana', 'Чимгане': 'tʃʲimɡˈanʲɪ', 'Камчик': 'kʌmtʃʲˈik', 'Камчике': 'kʌmtʃʲˈikʲɪ',
              'облака': 'ʌbɭʌkˈɑ', 'Облака': 'ʌbɭʌkˈɑ', 'Наманган': 'nʌmʌnɡˈan', 'Наманганe': 'nʌmʌnɡˈanʲɪ', 'Карши': 'kʌrʃˈɨ', 'Амирсой': 'ʌmʲirsˈoj',
              'Амирсое': 'ʌmʲirsˈojɪ', 'Бельдерсай': 'bʲɪlʲdʲɪrsˈaj', 'Нукус': 'nukˈus', 'Термез': 'tʲɪrmʲˈɛz', 'Ургенч': 'urɡʲˈentʃʲ'}
    t = re.sub(r'(?<![А-Яа-яЁё])(' + '|'.join(sorted(STRESS, key=len, reverse=True)) + r')(?![А-Яа-яЁё])', lambda m: '[[ ' + STRESS[m.group(1)] + ' ]]', t)
    # a date: "3 декабря" → "третьего декабря"
    MON = 'января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря'
    def gen(m):
        o = num2words(int(m.group(1)), lang='ru', to='ordinal'); o = re.sub(r'третий$', 'третьего', o); o = re.sub(r'(ый|ий|ой)$', 'ого', o)
        return o + ' ' + m.group(2)
    t = re.sub(rf'(\d+)\s+({MON})', gen, t)
    t = re.sub(r'\b1,5\s?км', 'полтора километра', t)
    t = re.sub(r'(\d+),(\d)', lambda m: w(m.group(1)) + ' и ' + w(m.group(2)) + ' десятых', t)
    t = t.replace(' десятых км', ' десятых километра').replace(' десятых градус', ' десятых градуса')
    t = re.sub(r'([+−-])\s?(\d+)°', lambda m: ('плюс ' if m.group(1) == '+' else 'минус ') + w(m.group(2)) + ' ' + plural(m.group(2), 'градус', 'градуса', 'градусов'), t)
    t = re.sub(r'(\d+)°', lambda m: w(m.group(1)) + ' ' + plural(m.group(1), 'градус', 'градуса', 'градусов'), t)
    t = re.sub(r'(\d+)\s?км', lambda m: w(m.group(1)) + ' ' + plural(m.group(1), 'километр', 'километра', 'километров'), t)
    t = re.sub(r'(\d+)\s?%', lambda m: w(m.group(1)) + ' ' + plural(m.group(1), 'процент', 'процента', 'процентов'), t)
    t = re.sub(r'(\d+)', lambda m: w(m.group(1)), t)
    return t


def tts(text, path):
    subprocess.run(['piper', '-m', os.environ['PIPER_MODEL'], '-f', str(path), '--length_scale', '0.95', '--sentence_silence', '0.25'],
                   input=speakable(text).encode('utf-8'), check=True, capture_output=True)
    with wave.open(str(path)) as f:
        sr, n, ch = f.getframerate(), f.getnframes(), f.getnchannels(); a = np.frombuffer(f.readframes(n), '<i2').astype(np.float32) / 32768
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    if sr != SR: a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
    return a


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    T = json.load(open(ROOT / 'tools' / 'explain_topics.json', encoding='utf-8'))
    which = sys.argv[2] if len(sys.argv) > 2 else 'auto'
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5)).date()
    fresh = [t for t in T if t.get('day') == today.isoformat()]  # a topic written for today (the daily task) comes first
    topic = (fresh[-1] if fresh else T[today.toordinal() % len(T)]) if which == 'auto' else next(t for t in T if t['id'] == which)
    langs = (sys.argv[3] if len(sys.argv) > 3 else 'uz,ru').split(',')
    render(topic, out, langs)
    json.dump({'id': topic['id'], 'uz': topic['uz']['title'], 'ru': topic['ru']['title']}, open(out / 'explain.json', 'w'), ensure_ascii=False)


def render(topic, out, langs, name='explain', extra=None, tag=None):
    """topic: {scene:[…], uz:{title, slides}, ru:{…}} → out/<name>_<lang>.mp4. extra: more data for the scenes (D.extra); tag: the line under the title."""
    from playwright.sync_api import sync_playwright
    import music
    Q = [qr('https://t.me/ObHavo_ECMWF_bot'), qr('https://t.me/osmon_obhavo')]
    for lang in langs:
        L = topic[lang]; tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir()
        voice = (lang == 'ru' and os.environ.get('PIPER_MODEL')) or (lang == 'uz' and os.environ.get('NAVOIY'))
        dur, clips = topic.get('dur'), []  # (unvoiced: the topic may set each slide's length)
        if voice and lang == 'uz':  # Uzbek: Navoiy TTS (tools/navoiy_tts.py), 24 kHz → 44.1 kHz
            import navoiy_tts
            for x in [L['title']] + L['slides']:
                a, sr = navoiy_tts.speak(x); clips.append(np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a))
            dur = [max(2.6, len(clips[0]) / SR + 0.9)] + [max(5.0, len(c) / SR + 1.1) for c in clips[1:]]
        elif voice:
            clips = [tts(x, tmp / f'v{i}.wav') for i, x in enumerate([L['title']] + L['slides'])]
            dur = [max(2.6, len(clips[0]) / SR + 0.9)] + [max(5.0, len(c) / SR + 1.1) for c in clips[1:]]
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
            pg.goto((ROOT / 'tools' / 'explain_scene.html').as_uri()); pg.wait_for_timeout(1500)
            n = pg.evaluate('d => window.init(d)', dict(lang=lang, title=L['title'], slides=L['slides'], scene=topic['scene'], tag=(tag or TAG)[lang], more=MORE[lang], qr=Q, dur=dur, extra=extra))
            for k in range(n):
                pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k:05d}.jpg'), type='jpeg', quality=90)
            br.close()
        secs = n / 30; mus = music.make_bright(secs)
        if voice:  # the voice track: each sentence 0.35 s into its slide; the music lower while it speaks
            v = np.zeros(len(mus)); at = 0.0
            for c, d in zip(clips, dur):
                s = int((at + 0.35) * SR); e = min(len(v), s + len(c)); v[s:e] += c[:e - s]; at += d
            env = np.convolve((np.abs(v) > 0.01).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), 'same')
            gain = 0.85 - 0.6 * np.clip(env * 3, 0, 1)
            mix = mus * gain[:, None] * 0.7 + (v / max(1e-6, np.abs(v).max()) * 0.8)[:, None]
            mix /= max(1.0, np.abs(mix).max() / 0.95)
        else:
            mix = mus
        music.write(tmp / 'm.wav', mix)
        part = out / f'.{name}_{lang}.part.mp4'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%05d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a',
                        '-vf', 'format=yuv420p', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(part)], check=True)
        part.replace(out / f'{name}_{lang}.mp4'); shutil.rmtree(tmp); print(out / f'{name}_{lang}.mp4', round(secs, 1), 's', 'voiced' if voice else '', flush=True)


if __name__ == '__main__':
    main()
