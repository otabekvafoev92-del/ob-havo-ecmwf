"""An original, light winter / December tune for the forecast videos, synthesised from scratch (no samples, no borrowed melody):
celesta-like bells playing a cheerful melody, a music-box sparkle, soft sleigh bells, a round pizzicato bass and a warm, quiet organ;
D major, I–vi–IV–V, 104 bpm, faded in and out.
Usage: python3 tools/music.py out.wav [seconds]"""
import sys, wave
import numpy as np

SR = 44100
BPM = 104
BEAT = 60 / BPM


def note(m):  # MIDI number -> Hz
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a=0.004, d=1.5):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t * d)


def bell(f, dur, d=3.2):  # celesta / glockenspiel: a sine with a few bright, quickly fading partials
    n = int(SR * dur); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * env(n, 0.003, d)
    s += 0.35 * np.sin(2 * np.pi * f * 2 * t) * env(n, 0.002, d * 2.2)
    s += 0.12 * np.sin(2 * np.pi * f * 3.01 * t) * env(n, 0.002, d * 3.5)
    s += 0.05 * np.sin(2 * np.pi * f * 4.2 * t) * env(n, 0.001, d * 6)
    r = int(0.05 * SR); s[-r:] *= np.linspace(1, 0, r)
    return s


def pizz(f, dur):  # a round plucked bass
    n = int(SR * dur); t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)) * env(n, 0.006, 4.5)
    r = int(0.04 * SR); s[-r:] *= np.linspace(1, 0, r)
    return s


def organ(fs, dur):  # a warm, quiet chord: sines only, slow swell
    n = int(SR * dur); t = np.arange(n) / SR; s = np.zeros(n)
    for f in fs: s += np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    s *= np.minimum(1, t / 0.35) * np.clip((dur - t) / 0.35, 0, 1) * (1 + 0.04 * np.sin(2 * np.pi * 5 * t))
    return s / len(fs)


def sleigh(rng, dur=0.09):  # a jingle: a few high metallic partials and a little noise
    n = int(SR * dur); t = np.arange(n) / SR; s = np.zeros(n)
    for f in rng.uniform(5200, 9800, 5): s += np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
    s = s / 5 + 0.3 * rng.uniform(-1, 1, n)
    return s * env(n, 0.002, 38)


def make(seconds=20.0, seed=11):
    rng = np.random.default_rng(seed); n = int(SR * seconds); L = np.zeros(n); R = np.zeros(n); t = np.arange(n) / SR
    def add(sig, start, pan=0.5, g=1.0):
        s = int(start * SR); e = min(n, s + len(sig))
        if s >= n: return
        L[s:e] += sig[:e - s] * g * (1 - pan); R[s:e] += sig[:e - s] * g * pan
    # D major: D, Bm, G, A (two bars each half of the phrase)
    chords = [[62, 66, 69], [59, 62, 66], [55, 59, 62], [57, 61, 64]]
    bass = [38, 35, 43, 45]
    # the melody, in beats: (MIDI, length); one 4-bar phrase, the second time ending home
    m1 = [(74, 1), (76, .5), (78, .5), (81, 1), (78, 1),   (78, 1), (76, .5), (74, .5), (71, 2),
          (79, 1), (78, .5), (76, .5), (74, 1), (71, 1),   (73, 1), (74, .5), (76, .5), (73, 2)]
    m2 = m1[:14] + [(76, 1), (73, .5), (76, .5), (74, 2)]
    bar = 4 * BEAT; start = 0.0; k = 0
    while start < seconds:
        ci = (k - 1) % 4; ch = chords[ci]  # bar 0 is an A (the lead-in), then D, Bm, G, A under the melody
        add(organ([note(x) for x in ch], bar + 0.2), start, 0.5, 0.11)
        for b, x in ((0, bass[ci]), (2, bass[ci] + 7)):
            add(pizz(note(x), BEAT * 1.5), start + b * BEAT, 0.5, 0.36)
        # music-box sparkle: the chord broken upward, two octaves up, on the off-beats
        for i in range(4):
            add(bell(note(ch[i % 3] + 24), 0.6, 6.0), start + i * BEAT + BEAT / 2, 0.25 if i % 2 else 0.75, 0.05)
        if start >= bar:  # sleigh bells from the second bar
            for i in range(8):
                add(sleigh(rng), start + i * BEAT / 2, 0.6, 0.09 if i % 2 else 0.05)
        k += 1; start += bar
    # the melody from the second bar
    pos = bar; phrase = 0
    while pos < seconds:
        for x, l in (m1 if phrase % 2 == 0 else m2):
            add(bell(note(x), max(0.5, l * BEAT + 0.3)), pos, 0.45, 0.26); pos += l * BEAT
        phrase += 1
    for d, g in ((0.19, 0.18), (0.31, 0.12)):  # a short, bright room
        k_ = int(d * SR); L[k_:] += R[:-k_] * g; R[k_:] += L[:-k_] * g
    mix = np.stack([L, R], 1)
    mix *= (np.minimum(1, t / 0.6) * np.minimum(1, (seconds - t) / 2.0))[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.5
    return mix


def make_calm(seconds=30.0, seed=5):
    """A calm, warm background for explainers: a soft organ in major (C, Am, F, G), slow bells on a pentatonic line, a little room."""
    rng = np.random.default_rng(seed); n = int(SR * seconds); L = np.zeros(n); R = np.zeros(n); t = np.arange(n) / SR
    def add(sig, start, pan=0.5, g=1.0):
        s = int(start * SR); e = min(n, s + len(sig))
        if s >= n: return
        L[s:e] += sig[:e - s] * g * (1 - pan); R[s:e] += sig[:e - s] * g * pan
    beat = 60 / 72; bar = 4 * beat
    chords = [[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]]; bass = [36, 33, 41, 43]
    penta = [72, 74, 76, 79, 81, 84]
    start = 0.0; k = 0
    while start < seconds:
        ch = chords[k % 4]
        add(organ([note(x) for x in ch], bar + 0.4), start, 0.5, 0.20)
        add(pizz(note(bass[k % 4]), bar * 0.9) * 0.8, start, 0.5, 0.22)
        for b in (0, 1.5, 2.5) if k % 2 == 0 else (0.5, 2):
            x = penta[int(rng.integers(0, len(penta)))]
            add(bell(note(x), 2.2, 1.6), start + b * beat, 0.35 + 0.3 * rng.random(), 0.13)
        k += 1; start += bar
    for d, g in ((0.27, 0.25), (0.41, 0.18), (0.63, 0.12)):
        k_ = int(d * SR); L[k_:] += R[:-k_] * g; R[k_:] += L[:-k_] * g
    mix = np.stack([L, R], 1)
    mix *= (np.minimum(1, t / 1.5) * np.minimum(1, (seconds - t) / 2.5))[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.45
    return mix


def make_bright(seconds=30.0, seed=9):
    """A light, upbeat background for explainers: marimba-like plucks, a round bass, a soft kick and claps; F major, 112 bpm."""
    rng = np.random.default_rng(seed); n = int(SR * seconds); L = np.zeros(n); R = np.zeros(n); t = np.arange(n) / SR
    def add(sig, start, pan=0.5, g=1.0):
        s = int(start * SR); e = min(n, s + len(sig))
        if s >= n: return
        L[s:e] += sig[:e - s] * g * (1 - pan); R[s:e] += sig[:e - s] * g * pan
    def marimba(f, dur=0.5):
        m = int(SR * dur); tt = np.arange(m) / SR
        s = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 4 * f * tt) * np.exp(-tt * 40)) * np.exp(-tt * 9) * np.minimum(1, tt / 0.002)
        return s
    beat = 60 / 112; bar = 4 * beat
    chords = [[65, 69, 72], [62, 65, 69], [70, 74, 77], [72, 76, 79]]; bass = [41, 38, 46, 48]  # F, Dm, Bb, C
    pat = [0, 2, 1, 2, 0, 2, 1, 2]
    start = 0.0; k = 0
    while start < seconds:
        ch = chords[k % 4]
        for i, j in enumerate(pat):
            add(marimba(note(ch[j] + 12)), start + i * beat / 2, 0.3 + 0.4 * (i % 2), 0.16)
        for b in range(4):
            add(pizz(note(bass[k % 4] + (7 if b == 2 else 0)), beat * 0.9), start + b * beat, 0.5, 0.30)
            if start >= bar:
                mk = int(0.2 * SR); tk = np.arange(mk) / SR
                add(np.sin(2 * np.pi * (50 + 60 * np.exp(-tk * 35)) * tk) * np.exp(-tk * 16) * np.minimum(1, tk / 0.003), start + b * beat, 0.5, 0.30)
                if b in (1, 3):
                    mc = int(0.12 * SR); cl = rng.uniform(-1, 1, mc) * np.exp(-np.arange(mc) / SR * 45); cl = cl - np.convolve(cl, np.ones(8) / 8, 'same')
                    add(cl, start + b * beat, 0.55, 0.12)
        k += 1; start += bar
    mix = np.stack([L, R], 1)
    mix *= (np.minimum(1, t / 0.8) * np.minimum(1, (seconds - t) / 2.0))[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.5
    return mix


def write(path, mix):
    pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    write(sys.argv[1], make(float(sys.argv[2]) if len(sys.argv) > 2 else 20.0))
