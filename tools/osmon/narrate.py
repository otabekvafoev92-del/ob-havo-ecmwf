"""OSMON narration for the channel films (the owner, 02.01.2027: «сделай их со звуком» — voice + quiet music; the Russian films with a
Russian voice). One place for: the voices (ElevenLabs library voices only), number words, the mix of voice and music.

  UZ: Akmal (lfURk3CpW1Pit4p2rQoL, approved 27–28.12.2026) — fallback: Edge uz-UZ-SardorNeural
  RU: Sergei — Deep, Warm & Thoughtful (6RkJJz0pswOH4InYva25, ElevenLabs library, for the owner's approval 02.01.2027) — fallback: Edge ru-RU-DmitryNeural
A film is read by ONE voice: if any line fails at ElevenLabs, the whole language falls back to its Edge voice."""
import asyncio, os, pathlib, subprocess, sys, time

VOICE = {'uz': 'lfURk3CpW1Pit4p2rQoL', 'ru': '6RkJJz0pswOH4InYva25'}
EDGE = {'uz': ('uz-UZ-SardorNeural', '-6%'), 'ru': ('ru-RU-DmitryNeural', '-4%')}

ONES_UZ = ['nol', 'bir', 'ikki', 'uch', 'to‘rt', 'besh', 'olti', 'yetti', 'sakkiz', 'to‘qqiz']
TENS_UZ = ['', 'o‘n', 'yigirma', 'o‘ttiz', 'qirq', 'ellik', 'oltmish', 'yetmish', 'sakson', 'to‘qson']


def uz_num(n):
    n = int(round(abs(n)))
    if n < 10: return ONES_UZ[n]
    if n < 100: t, o = divmod(n, 10); return TENS_UZ[t] + ('' if o == 0 else ' ' + ONES_UZ[o])
    if n < 1000:
        h, r = divmod(n, 100); return ('' if h == 1 else ONES_UZ[h] + ' ') + 'yuz' + ('' if r == 0 else ' ' + uz_num(r))
    th, r = divmod(n, 1000); return ('' if th == 1 else uz_num(th) + ' ') + 'ming' + ('' if r == 0 else ' ' + uz_num(r))


def uz_deg(t):
    r = int(round(t)); return 'nol daraja' if r == 0 else f"{uz_num(r)} daraja {'sovuq' if r < 0 else 'iliq'}"


ONES_RU = ['ноль', 'один', 'два', 'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять', 'десять', 'одиннадцать', 'двенадцать', 'тринадцать',
           'четырнадцать', 'пятнадцать', 'шестнадцать', 'семнадцать', 'восемнадцать', 'девятнадцать']
TENS_RU = ['', '', 'двадцать', 'тридцать', 'сорок', 'пятьдесят', 'шестьдесят', 'семьдесят', 'восемьдесят', 'девяносто']
HUND_RU = ['', 'сто', 'двести', 'триста', 'четыреста', 'пятьсот', 'шестьсот', 'семьсот', 'восемьсот', 'девятьсот']
ORD_GEN_RU = ['', 'первого', 'второго', 'третьего', 'четвёртого', 'пятого', 'шестого', 'седьмого', 'восьмого', 'девятого', 'десятого', 'одиннадцатого',
              'двенадцатого', 'тринадцатого', 'четырнадцатого', 'пятнадцатого', 'шестнадцатого', 'семнадцатого', 'восемнадцатого', 'девятнадцатого',
              'двадцатого', 'двадцать первого', 'двадцать второго', 'двадцать третьего', 'двадцать четвёртого', 'двадцать пятого', 'двадцать шестого',
              'двадцать седьмого', 'двадцать восьмого', 'двадцать девятого', 'тридцатого', 'тридцать первого']


def ru_num(n):
    n = int(round(abs(n)))
    if n < 20: return ONES_RU[n]
    if n < 100: t, o = divmod(n, 10); return TENS_RU[t] + ('' if o == 0 else ' ' + ONES_RU[o])
    if n < 1000: h, r = divmod(n, 100); return HUND_RU[h] + ('' if r == 0 else ' ' + ru_num(r))
    th, r = divmod(n, 1000)
    w = 'тысяча' if th % 10 == 1 and th % 100 != 11 else 'тысячи' if th % 10 in (2, 3, 4) and th % 100 not in (12, 13, 14) else 'тысяч'
    pre = '' if th == 1 else 'две ' if th == 2 else ru_num(th) + ' '
    return f"{pre}{w}" + ('' if r == 0 else ' ' + ru_num(r))


def ru_deg(t):
    """+9 → «плюс девять», −5 → «минус пять», 0 → «ноль» (the temperature as the weather presenters say it)"""
    r = int(round(t)); return 'ноль' if r == 0 else f"{'плюс' if r > 0 else 'минус'} {ru_num(r)}"


def _eleven(texts, d, lang):
    import requests
    from concurrent.futures import ThreadPoolExecutor
    key = os.environ.get('ELEVENLABS_API_KEY', '')
    if not key: return False
    def one(it):
        i, t = it
        for k in range(3):
            try:
                r = requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE[lang]}?output_format=mp3_44100_128', timeout=60,
                                  headers={'xi-api-key': key, 'Content-Type': 'application/json'},
                                  json=dict(text='[calm, measured] ' + t, model_id='eleven_v4',
                                            voice_settings=dict(stability=0.6, similarity_boost=0.8, style=0.0, speed=1.0 if lang == 'uz' else 1.05)))
                if r.status_code == 200 and len(r.content) > 2000: (d / f'{i}.mp3').write_bytes(r.content); return True
                print('ElevenLabs', lang, r.status_code, r.text[:160], flush=True)
                if r.status_code in (400, 401, 402, 403): return False
            except Exception as e: print('ElevenLabs', e, flush=True)
            time.sleep(2 + 2 * k)
        return False
    with ThreadPoolExecutor(3) as ex: return all(ex.map(one, enumerate(texts)))


def speak(texts, d, lang):
    """each line → d/i.mp3; returns (the lengths in s, the voice used). Uzbek with the proper letters ʻ and ʼ."""
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True)
    tx = [t.replace('‘', 'ʻ').replace('’', 'ʼ') for t in texts] if lang == 'uz' else list(texts)
    used = 'eleven' if os.environ.get('OSMON_VOICE', 'eleven') == 'eleven' and _eleven(tx, d, lang) else 'edge'
    if used == 'edge':
        for f in d.glob('*.mp3'): f.unlink()
        async def one(i, t):
            import edge_tts
            v, rate = EDGE[lang]
            for k in range(3):
                try: await edge_tts.Communicate(t, v, rate=rate).save(str(d / f'{i}.mp3')); return
                except Exception: await asyncio.sleep(1 + k)
        async def all_(): await asyncio.gather(*[one(i, t) for i, t in enumerate(tx)])
        asyncio.run(all_())
    for p in d.glob('*.mp3'):   # the clips' own leading / trailing silence off (the timing then follows the words)
        q = p.with_suffix('.t.mp3')
        r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(p), '-af', 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,adelay=60|60',
                            '-c:a', 'libmp3lame', '-b:a', '128k', str(q)])
        if r.returncode == 0 and q.stat().st_size > 1500: q.replace(p)
        elif q.exists(): q.unlink()
    out = []
    for i in range(len(texts)):
        p = d / f'{i}.mp3'
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True) if p.exists() else None
        out.append(float(r.stdout.strip() or 0) if r else 0.0)
    if not all(out): raise SystemExit(f'the {lang} voice failed')
    print('voice', lang, used, 'lines (s):', ' '.join(f'{x:.1f}' for x in out), flush=True)
    return out, used


def mix(video, d, starts, out, music=None, music_vol=0.22, abr='112k'):
    """the voice lines (d/i.mp3 at their start times, s) over the film, with the quiet music (a WAV) under them; loudness for phones"""
    ins, flt = [], []
    for i, t in enumerate(starts):
        ins += ['-i', str(pathlib.Path(d) / f'{i}.mp3')]; ms = int(t * 1000)
        flt.append(f'[{i + 1}:a]aresample=48000,highpass=f=70,adelay={ms}|{ms}[v{i}]')
    vo = ''.join(f'[v{i}]' for i in range(len(starts))) + f'amix=inputs={len(starts)}:normalize=0[vo]'
    if music:
        ins += ['-i', str(music)]; k = len(starts) + 1
        fc = ';'.join(flt) + ';' + vo + f';[{k}:a]aresample=48000,volume={music_vol}[m];[m][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000[a]'
    else: fc = ';'.join(flt) + ';' + vo + ',apad,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000[a]'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(video), *ins, '-filter_complex', fc, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', abr,
                    '-shortest', '-movflags', '+faststart', str(out)], check=True)


def check_no_overlap(starts, durs, gap=0.2):
    for i in range(1, len(starts)):
        assert starts[i] >= starts[i - 1] + durs[i - 1] + gap - 1e-6, f'voice overlap at line {i}'


def ru_plural(n, one, few, many):
    n = abs(int(n)); return one if n % 10 == 1 and n % 100 != 11 else few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many
