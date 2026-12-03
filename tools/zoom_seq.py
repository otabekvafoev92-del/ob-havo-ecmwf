"""A smooth camera move from the whole country to one region, drawn for real (each frame is the engine's own map at an in-between extent),
so it stays sharp. Usage: python tools/zoom_seq.py DATA OUT --lat 42.46 --lon 59.61 --name NAME [--n 12] [--lang uz]
Writes OUT/z_000.png … and OUT/zoom_<lang>.mp4 (the frames blended to 25 fps)."""
import sys, os, math, pathlib, argparse, subprocess, shutil
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'prob'))
import place15 as P15
import prob15_video as PV


def views(data, out, lang, lat, lon, name):
    got = []
    P15.render = lambda data_, out_, lang_, view: (got.append(view), out_ / 'x.mp4')[1]  # capture the two views instead of drawing them
    P15.json.dump = lambda *a, **k: None
    sys.argv = ['place15', str(data), str(out), '--lang', lang, '--lat', str(lat), '--lon', str(lon), '--name', name, '--iso', 'UZ']
    P15.main()
    return got  # [country, place]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('data'); ap.add_argument('out'); ap.add_argument('--lat', type=float, required=True); ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--name', default='Region'); ap.add_argument('--n', type=int, default=12); ap.add_argument('--lang', default='uz'); ap.add_argument('--part', default='0/1'); ap.add_argument('--join', action='store_true'); ap.add_argument('--nojoin', action='store_true')
    a = ap.parse_args(); data, out = pathlib.Path(a.data), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.join:  # the frames are all here: blend them into one smooth clip (a few key frames a second, 25 fps out)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '25', '-i', str(out / 'z_%03d.png'), '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '18', str(out / f'zoom_{a.lang}.mp4')], check=True); return
    pk, pn = map(int, a.part.split('/'))
    vc, vp = views(data, out, a.lang, a.lat, a.lon, a.name)
    h0 = vc['lat'][1] - vc['lat'][0]; h1 = vp['lat'][1] - vp['lat'][0]
    c0 = (sum(vc['lat']) / 2, vc['lc']); c1 = (sum(vp['lat']) / 2, vp['lc'])
    me = (a.name, a.name, a.lat, a.lon); towns = [me] + [x for x in vc['towns'] if x[0] != a.name and math.hypot((x[3] - a.lon) * math.cos(math.radians(a.lat)), x[2] - a.lat) > 0.45]  # the country's town at the same place is the same label (no double Toshkent)  # the country's towns plus the region itself, the same list in every frame
    PV.FOG = str(data / 'fog.npz') if (data / 'fog.npz').exists() else None
    npz = data / 'prob.npz'
    for i in range(a.n):
        if i % pn != pk: continue
        t = i / (a.n - 1); e = t * t * t * (t * (6 * t - 15) + 10)  # smootherstep: a very gentle start and stop
        h = h0 ** (1 - e) * h1 ** e; cl = (c0[0] * (1 - e) + c1[0] * e, c0[1] * (1 - e) + c1[1] * e)
        v = dict(vp); v['lat'] = (cl[0] - h / 2, cl[0] + h / 2); v['lc'] = cl[1]  # one fixed look for the whole move: the region's borders, smoothing and towns
        v['towns'] = towns; v['main'] = a.name; v['nochart'] = True
        PV.main(str(npz), str(data / 'wx.npz'), str(out), [a.lang], only=3, view=v)
        V = PV.CTX['videos'][a.lang]; j = min(len(V['frames']) - 1, 10)  # the first frame after the intro card
        PV.draw((a.lang, j)); shutil.copy(pathlib.Path(V['dir']) / f'{j:04d}.png', out / f'z_{i:03d}.png'); print('frame', i, round(h, 2), flush=True)



if __name__ == '__main__':
    main()
