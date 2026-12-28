"""Motion QC: the frame-to-frame change of a film; a frame that changes far more than its neighbours is a jump (a cut, a scale step, a flash).
  python3 tools/synoptic/qc_motion.py FILM.mp4   → prints the jumps (time, size); exit 1 if any"""
import sys, cv2, numpy as np
cap = cv2.VideoCapture(sys.argv[1]); fps = cap.get(cv2.CAP_PROP_FPS) or 30; prev = None; d = []
while True:
    ok, f = cap.read()
    if not ok: break
    g = cv2.cvtColor(cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    if prev is not None: d.append(float(np.mean(np.abs(g - prev))))
    prev = g
d = np.array(d); J = [(round((i + 1) / fps, 2), round(v, 2)) for i, v in enumerate(d) if v > max(3.0 * np.median(d[max(0, i - 8):i + 9]), 1.5)]
print(f'frames {len(d) + 1} · median change {np.median(d):.2f} · max {d.max():.2f} · jumps {len(J)} {[(a, float(b)) for a, b in J[:60]]}')
sys.exit(1 if J else 0)
