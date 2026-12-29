"""Flash / blink audit of a film (the owner, 29.12.2026: «моргание в конце»): a model step whose picture differs strongly from BOTH
neighbours while the neighbours are alike (A → B → A), or a sudden change of the whole picture's brightness, is a blink.
  python3 tools/radar/qc_flash.py FILM.mp4 [FILM2.mp4 …] → one JSON line per film, exit 1 if any film blinks"""
import json, sys
import cv2, numpy as np


def steps_of(path):
    """the film cut into its held pictures (a step = a run of nearly equal frames); the map band only"""
    cap = cv2.VideoCapture(path); fr = []; i = 0
    while True:
        ok, f = cap.read()
        if not ok: break
        fr.append(cv2.resize(f, (480, 270), interpolation=cv2.INTER_AREA).astype(np.float32)[30:200]); i += 1
    segs = []; start = 0
    for j in range(1, len(fr) + 1):
        if j == len(fr) or float(np.mean(np.abs(fr[j] - fr[j - 1]))) > 1.5:
            segs.append((start, j - 1, np.mean(fr[start:j], axis=0))); start = j
    return segs, len(fr)


bad = False
for p in sys.argv[1:]:
    segs, n = steps_of(p); flash = []; bright = []
    for k in range(1, len(segs)):
        a, b = segs[k - 1][2], segs[k][2]
        db = float(b.mean() - a.mean())
        if abs(db) > 6: bright.append(dict(frame=segs[k][0], brightness_change=round(db, 1)))
        if k + 1 < len(segs):
            c = segs[k + 1][2]; dab, dbc, dac = (float(np.mean(np.abs(x - y))) for x, y in ((a, b), (b, c), (a, c)))
            if dab > 6 and dbc > 6 and dac < 0.5 * min(dab, dbc): flash.append(dict(frames=f'{segs[k][0]}-{segs[k][1]}', diff_in=round(dab, 1), diff_out=round(dbc, 1), across=round(dac, 1)))
    ok = not flash; bad |= not ok   # brightness jumps are reported (a real day/night change can be large), a flash fails the film
    print(json.dumps(dict(film=p, frames=n, pictures=len(segs), flashes=flash, brightness_jumps=bright, ok=ok), ensure_ascii=False))
sys.exit(1 if bad else 0)
