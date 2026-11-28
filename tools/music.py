"""An original, light background tune for the forecast videos, synthesised from scratch (no samples, nothing borrowed):
soft and calm: a warm pad, a quiet plucked arpeggio, a round bass and a little room echo, no drums; I–V–vi–IV in C, 80 bpm, faded in and out.
Usage: python3 tools/music.py out.wav [seconds]"""
import sys, wave
import numpy as np

SR = 44100
BPM = 80
BEAT = 60 / BPM


def note(m):  # MIDI number -> Hz
    return 440.0 * 2 ** ((m - 69) / 12)


def lowpass(x, a):  # one-pole low-pass, a in (0, 1): smaller = darker
    y = np.empty_like(x); acc = 0.0
    for i in range(len(x)): acc += a * (x[i] - acc); y[i] = acc
    return y


def pluck(f, dur, rng, bright=0.5):  # Karplus–Strong string
    n = int(SR * dur); p = max(2, int(SR / f)); buf = rng.uniform(-1, 1, p); out = np.empty(n)
    buf = lowpass(buf, bright); i = 0
    for k in range(n):
        out[k] = buf[i]; j = (i + 1) % p; buf[i] = 0.996 * 0.5 * (buf[i] + buf[j]); i = j
    a = int(0.004 * SR); out[:a] *= np.linspace(0, 1, a); out *= np.exp(-np.arange(n) / SR * 3.0); r = int(0.08 * SR); out[-r:] *= np.linspace(1, 0, r)  # no clicks at either end of a note
    return out


def make(seconds=20.0, seed=7):
    rng = np.random.default_rng(seed); n = int(SR * seconds); L = np.zeros(n); R = np.zeros(n)
    t = np.arange(n) / SR
    chords = [[60, 64, 67, 72], [55, 62, 67, 71], [57, 60, 64, 69], [53, 60, 65, 69]]  # C, G, Am, F
    bass = [36, 43, 45, 41]
    bar = 4 * BEAT
    def add(sig, start, pan=0.5, g=1.0):
        s = int(start * SR); e = min(n, s + len(sig))
        if s >= n: return
        L[s:e] += sig[:e - s] * g * (1 - pan) * 2 ** 0.5 / 1.41; R[s:e] += sig[:e - s] * g * pan * 2 ** 0.5 / 1.41
    k = 0; start = 0.0
    while start < seconds:
        ch = chords[k % 4]
        # pad: detuned saws, darkened, slow swell over the bar
        m = int((bar + 0.6) * SR); tt = np.arange(m) / SR; pad = np.zeros(m)  # overlaps the next bar: no gap between chords
        for x in ch:
            for d in (-0.07, 0.07):
                ph = (note(x) * (1 + d / 100 * 12) * tt) % 1.0; pad += (2 * ph - 1)
        pad = lowpass(pad / 8, 0.035) * np.minimum(1, tt / 0.6) * np.clip((bar + 0.6 - tt) / 0.9, 0, 1)
        add(pad, start, 0.5, 0.30)
        # bass: soft sine on beats 1 and 3
        for b in (0, 2):
            m2 = int(BEAT * 1.6 * SR); tb = np.arange(m2) / SR
            add(np.sin(2 * np.pi * note(bass[k % 4]) * tb) * np.exp(-tb * 2.2) * np.minimum(1, tb / 0.01), start + b * BEAT, 0.5, 0.26)
        # arpeggio: eighth notes up and down the chord, an octave up, alternating sides
        seq = [ch[0], ch[1], ch[2], ch[3], ch[2] + 12, ch[3], ch[2], ch[1]]
        for i, x in enumerate(seq):
            add(pluck(note(x + 12), BEAT * 1.4, rng, 0.10) * 0.9, start + i * BEAT / 2, 0.38 if i % 2 else 0.62, 0.11)
        k += 1; start += bar
    for d, g in ((0.23, 0.32), (0.37, 0.26), (0.53, 0.2), (0.71, 0.14)):  # a soft room: a few dark echoes, crossed between the sides
        k_ = int(d * SR); L[k_:] += lowpass(R[:-k_], 0.25) * g; R[k_:] += lowpass(L[:-k_], 0.25) * g
    mix = np.stack([L, R], 1)
    fade = np.minimum(1, t / 0.8) * np.minimum(1, (seconds - t) / 2.0)
    mix *= fade[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.45
    return mix


def write(path, mix):
    pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    write(sys.argv[1], make(float(sys.argv[2]) if len(sys.argv) > 2 else 20.0))
