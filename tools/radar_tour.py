"""One radar film: the whole world → a zoom into Asia → a zoom into Uzbekistan (in detail, with Tashkent's chart at the bottom).

22.12.2026 (the owner): «в радаре показать весь мир, потом приблизить и показать Азию, потом Узбекистан; когда приблизишься к Узбекистану,
снизу нужна динамика; так же для температуры и ветра; в осадках циклонов не надо».
The parts are the ready 72-hour radar films (tools/radar_video.py; their radar.json records where the map sits in the frame: mapbox, xlim, ylim, proj).
Between two parts the last frame of the first is zoomed, by the map's own geometry, onto the area of the next one, which fades in exactly in place.
Prompt: docs/radar-tour-prompt.md.

    python tools/radar_tour.py OUT --which precip --lang ru --parts world_dir asia_dir uz_dir [--names world asia b72]
"""
import argparse, json, math, pathlib, subprocess, sys, tempfile

import cv2
import numpy as np

W, H, FPS = 1920, 1080, 30
ZOOM_S, HOLD_S = 2.2, 0.35   # the flight between two parts, the pause on the last frame before it


def fy(lat, proj):
    if proj != 'miller': return float(lat)
    la = math.radians(max(-85.0, min(85.0, float(lat)))); return math.degrees(1.25 * math.log(math.tan(math.pi / 4 + 0.4 * la)))


def to_px(M, lon, lat):
    """a point of the map → its pixel in that film's frame"""
    x0, y0, x1, y1 = M['mapbox']; (a, b), (c, d) = M['xlim'], M['ylim']
    return x0 + (lon - a) / (b - a) * (x1 - x0), y1 - (fy(lat, M.get('proj', '')) - c) / (d - c) * (y1 - y0)


def frames(path):
    cap = cv2.VideoCapture(str(path))
    while True:
        ok, f = cap.read()
        if not ok: break
        if f.shape[1] != W or f.shape[0] != H: f = cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA)
        yield f
    cap.release()


def first_frame(path):
    return next(frames(path))


def ease(u): return u * u * (3 - 2 * u)


def flight(A, MA, B, MB):
    """the last frame of A zooms onto the area that B shows (B's map box), and B fades in where it lands"""
    ex = MB['xlim'], MB['ylim']
    # B's map corners in degrees (back from its own y if B is in Miller's y — the parts after the world are plain lon/lat)
    lo0, lo1 = ex[0]; la0, la1 = ex[1]
    if MB.get('proj') == 'miller': la0, la1 = [math.degrees(2.5 * math.atan(math.exp(0.8 * math.radians(v))) - 0.625 * math.pi) for v in (la0, la1)]
    (ax0, ay1), (ax1, ay0) = to_px(MA, lo0, la0), to_px(MA, lo1, la1)   # where B's area lies in A's frame
    bx0, by0, bx1, by1 = MB['mapbox']
    s_end = math.sqrt(((bx1 - bx0) / max(ax1 - ax0, 1)) * ((by1 - by0) / max(ay1 - ay0, 1)))
    ca, cb = np.array([(ax0 + ax1) / 2, (ay0 + ay1) / 2]), np.array([(bx0 + bx1) / 2, (by0 + by1) / 2]); c0 = np.array([W / 2, H / 2])
    n = int(ZOOM_S * FPS)
    for k in range(int(HOLD_S * FPS)): yield A
    for k in range(1, n + 1):
        u = ease(k / n); s = s_end ** u; w = (s - 1) / (s_end - 1) if abs(s_end - 1) > 1e-6 else u
        c = c0 + (ca - c0) * w; o = c0 + (cb - c0) * w
        M = np.float32([[s, 0, o[0] - s * c[0]], [0, s, o[1] - s * c[1]]])
        z = cv2.warpAffine(A, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # only the map flies: the header, the legend and the chart of A give way to B's in place (crossfade early on); the map's window glides from A's box to B's
        fc = ease(min(1.0, u / 0.35)); out = cv2.addWeighted(A, 1 - fc, B, fc, 0)
        r = [int(round(p_ + (q_ - p_) * u)) for p_, q_ in zip(MA['mapbox'], MB['mapbox'])]
        f = ease(min(1.0, max(0.0, (k / n - 0.55) / 0.45)))
        win = z[r[1]:r[3], r[0]:r[2]]
        out[r[1]:r[3], r[0]:r[2]] = win if f <= 0 else cv2.addWeighted(win, 1 - f, B[r[1]:r[3], r[0]:r[2]], f, 0)
        yield out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--which', default='precip'); ap.add_argument('--lang', default='ru')
    ap.add_argument('--parts', nargs='+', required=True); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    P = []
    for d in a.parts:
        d = pathlib.Path(d); M = json.load(open(d / 'radar.json')); v = d / f'radar_{a.which}_{a.lang}.mp4'
        if not v.exists() or 'mapbox' not in M: sys.exit(f'{v}: no film or no map box (rebuild the radar)')
        P.append((v, M))
    tmp = pathlib.Path(tempfile.mkdtemp()); silent = tmp / 'v.mp4'
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', str(silent)], stdin=subprocess.PIPE)
    durs, gaps, last = [], [], None
    for i, (v, M) in enumerate(P):
        if last is not None:
            B0 = first_frame(v); n = 0
            for f in flight(last, P[i - 1][1], B0, M): enc.stdin.write(f.tobytes()); n += 1
            gaps.append(n / FPS)
        n = 0
        for f in frames(v): enc.stdin.write(f.tobytes()); last = f; n += 1
        durs.append(n / FPS)
    enc.stdin.close(); enc.wait()
    # the sound: each part's own, a short swell of air in the flights (the parts' sounds faded in and out)
    ins, flt, k = [], [], 0
    for i, (v, M) in enumerate(P):
        ins += ['-i', str(v)]
        flt.append(f'[{i + 1}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{durs[i]:.3f},afade=t=in:d=0.4,afade=t=out:st={max(0, durs[i] - 0.6):.3f}:d=0.6[a{i}]')
    seq = []
    for i in range(len(P)):
        seq.append(f'[a{i}]')
        if i < len(gaps): flt.append(f'anullsrc=r=44100:cl=stereo,atrim=0:{gaps[i]:.3f}[g{i}]'); seq.append(f'[g{i}]')
    flt.append(''.join(seq) + f'concat=n={len(seq)}:v=0:a=1[aout]')
    res = out / f'rtour_{a.which}_{a.lang}.mp4'
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(silent), *ins, '-filter_complex', ';'.join(flt), '-map', '0:v', '-map', '[aout]',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(res)])
    if r.returncode: subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(silent), '-c', 'copy', '-movflags', '+faststart', str(res)], check=True)   # no sound in a part: the picture alone
    print('done', res.name, res.stat().st_size, round(sum(durs) + sum(gaps), 1), 's')


if __name__ == '__main__':
    main()
