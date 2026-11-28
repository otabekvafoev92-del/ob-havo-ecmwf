"""Voice-over for the channel's videos: Uzbek — Navoiy TTS (tools/navoiy_tts.py, env NAVOIY…), Russian — Piper dmitri (env PIPER_MODEL).
speak(lang, text) → numpy float32 mono at 44.1 kHz, or None when that language has no voice here.
mix(music, clips, starts) → the music lowered under the voice, the voice on top (both 44.1 kHz)."""
import os, subprocess, sys, tempfile, wave, pathlib
import numpy as np

SR = 44100
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def available(lang):
    return bool(os.environ.get('NAVOIY')) if lang == 'uz' else bool(os.environ.get('PIPER_MODEL')) if lang == 'ru' else False


def _resample(a, sr):
    return a if sr == SR else np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)


def speak(lang, text):
    if not available(lang): return None
    if lang == 'uz':
        import navoiy_tts
        a, sr = navoiy_tts.speak(text); return _resample(a, sr)
    from explain_video import speakable
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / 'v.wav'
        subprocess.run(['piper', '-m', os.environ['PIPER_MODEL'], '-f', str(p), '--length_scale', '0.95', '--sentence_silence', '0.25'],
                       input=speakable(text).encode('utf-8'), check=True, capture_output=True)
        with wave.open(str(p)) as f:
            sr, n, ch = f.getframerate(), f.getnframes(), f.getnchannels(); a = np.frombuffer(f.readframes(n), '<i2').astype(np.float32) / 32768
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    return _resample(a, sr)


def mix(mus, clips, starts):
    v = np.zeros(len(mus))
    for c, t in zip(clips, starts):
        if c is None: continue
        s = int(t * SR); e = min(len(v), s + len(c)); v[s:e] += c[:e - s]
    if not np.any(v): return mus
    env = np.convolve((np.abs(v) > 0.01).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), 'same')
    gain = 0.85 - 0.6 * np.clip(env * 3, 0, 1)
    out = mus * gain[:, None] * 0.7 + (v / max(1e-6, np.abs(v).max()) * 0.8)[:, None]
    return out / max(1.0, np.abs(out).max() / 0.95)
