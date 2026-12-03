"""PNG sequence → mp4 at 25 fps: every frame is held, then crossfaded into the next over the last part of its time
(a plain linear blend of the whole interval shows every label twice at its middle).
Usage: python tools/blend_seq.py FRAMES_DIR OUT.mp4 SECONDS_PER_FRAME [fade_share=0.5]"""
import sys, pathlib, subprocess, numpy as np
from PIL import Image
src, out, d = pathlib.Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]); share = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
fr = sorted(src.glob('*.png')); A = [np.asarray(Image.open(f).convert('RGB'), dtype=np.float32) for f in fr[:1]]
h, w = A[0].shape[:2]
p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', '25', '-i', '-', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
n = max(1, round(d * 25)); cur = A[0]
for k in range(len(fr)):
    nxt = np.asarray(Image.open(fr[k + 1]).convert('RGB'), dtype=np.float32) if k + 1 < len(fr) else None
    for j in range(n):
        t = j / n; a = min(1.0, max(0.0, (t - (1 - share)) / share)); a = a * a * (3 - 2 * a)
        im = cur if nxt is None or a <= 0 else cur * (1 - a) + nxt * a
        p.stdin.write(np.clip(im, 0, 255).astype(np.uint8).tobytes())
    cur = nxt if nxt is not None else cur
p.stdin.close(); p.wait()
