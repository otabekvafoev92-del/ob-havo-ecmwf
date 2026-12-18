"""A calm background track made from scratch (no samples, no one's copyright): soft pads on a slow chord loop, a light bell at given moments,
reverb by convolution with a decaying noise tail. 44.1 kHz stereo WAV, about −20 dBFS RMS, 1.5 s fade in and out (docs/globe3-prompt.md §6)."""
import sys, wave, numpy as np

SR = 44100
CHORDS = [(48, 55, 59, 64), (45, 52, 57, 60), (41, 48, 53, 57), (43, 50, 55, 59)]   # Cmaj7 · Am7 · Fmaj7 · G6 (MIDI), 2 bars each at 72 BPM


def hz(m): return 440.0 * 2 ** ((m - 69) / 12)


def pad(dur, notes, rng):
    t = np.arange(int(dur * SR)) / SR; out = np.zeros((len(t), 2))
    env = np.minimum(1, t / 1.6) * np.minimum(1, (dur - t) / 1.6).clip(0, 1)
    for n in notes:
        for det, pan in ((-0.07, 0.3), (0.07, 0.7)):
            f = hz(n + det); ph = rng.random() * 6.28
            s = np.sin(2 * np.pi * f * t + ph) + 0.3 * np.sin(4 * np.pi * f * t + ph) + 0.12 * np.sin(6 * np.pi * f * t)
            s *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.17 * t + ph)
            out[:, 0] += s * (1 - pan); out[:, 1] += s * pan
    return out * env[:, None] / (len(notes) * 2)


def bell(f, dur=3.0):
    t = np.arange(int(dur * SR)) / SR
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 1.6), (2.76, 0.4, 2.8), (5.4, 0.2, 4.5)))
    return np.stack([s * 0.55, s * 0.45], 1)


def make(path, seconds, bells=()):
    rng = np.random.default_rng(7); n = int(seconds * SR); mix = np.zeros((n + 6 * SR, 2))
    bar = 60 / 72 * 4; seg = 2 * bar; i = 0; t0 = 0.0
    while t0 < seconds:
        p = pad(seg + 1.6, CHORDS[i % 4], rng); a = int(t0 * SR); mix[a:a + len(p)] += p[:len(mix) - a]; t0 += seg; i += 1
    for tb in bells:
        b = bell(hz(76 if int(tb) % 2 else 79)) * 0.35; a = int(tb * SR); mix[a:a + len(b)] += b[:len(mix) - a]
    ir = rng.standard_normal((int(2.4 * SR), 2)) * np.exp(-np.arange(int(2.4 * SR)) / SR * 2.6)[:, None]; ir /= np.abs(ir).sum(0) / 20
    L = len(mix) + len(ir); nf = 1 << (L - 1).bit_length()
    wet = np.stack([np.fft.irfft(np.fft.rfft(mix[:, k], nf) * np.fft.rfft(ir[:, k], nf), nf)[:len(mix)] for k in (0, 1)], 1)
    y = (mix * 0.7 + wet * 0.3)[:n]
    tt = np.arange(n) / SR; y *= (np.minimum(1, tt / 1.5) * np.minimum(1, (seconds - tt) / 1.5).clip(0, 1))[:, None]
    rms = np.sqrt((y ** 2).mean()) + 1e-9; y *= 10 ** (-20 / 20) / rms; y = np.clip(y, -0.98, 0.98)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype('<i2').tobytes())


# Earlier API (make_calm / make_bright / write), still used by world_day, enso_video, explain_video, meteogram_cities
from music_legacy import make_calm, make_bright, write  # noqa: E402


if __name__ == '__main__':
    make(sys.argv[1], float(sys.argv[2]))
