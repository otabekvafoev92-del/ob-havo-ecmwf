"""One region's clip for the combined 14-province video: [republic hold + camera move in] + [the region, a frame every 3 hours, its own chart from zero] + [camera move out].
Usage: python tools/region_clip.py DATA OUT --lat --lon --name --lang uz --what zoom|seg15|seg48 [--zn 54]
zoom → OUT/zoom_in.mp4, OUT/zoom_out.mp4;  segN → OUT/seg15.mp4 / seg48.mp4 (silent, 25 fps, the frames dissolved into each other)."""
import sys, os, math, pathlib, argparse, subprocess, shutil, multiprocessing as mp
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'prob'))


def ff(*a): subprocess.run(['ffmpeg', '-y', '-v', 'error', *a], check=True)


SLOW = float(os.environ.get('SLOW', '2'))  # playback speed 0.5 = every frame is shown twice as long


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('data'); ap.add_argument('out'); ap.add_argument('--lat', type=float, required=True); ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--name', required=True); ap.add_argument('--lang', default='uz'); ap.add_argument('--what', required=True); ap.add_argument('--zn', type=int, default=54)
    a = ap.parse_args(); data, out = pathlib.Path(a.data), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.what == 'zoom':
        zd = out / 'zf'
        subprocess.run([sys.executable, '-u', '-W', 'ignore', str(ROOT / 'tools' / 'zoom_seq.py'), str(data), str(zd), '--lat', str(a.lat), '--lon', str(a.lon), '--name', a.name, '--n', str(a.zn), '--lang', a.lang, '--nojoin'], check=True)
        ff('-framerate', f'{25 / SLOW:.4f}', '-i', str(zd / 'z_%03d.png'), '-vf', 'framerate=fps=25:interp_start=0:interp_end=255:scene=100,format=yuv420p', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', str(out / 'zoom_in.mp4'))
        ff('-i', str(out / 'zoom_in.mp4'), '-vf', 'reverse', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', str(out / 'zoom_out.mp4'))
        shutil.copy(zd / 'z_000.png', out / 'republic.png'); shutil.rmtree(zd); return
    import place15 as P15, prob15_video as PV
    got = []
    P15.render = lambda data_, out_, lang_, view: (got.append(view), out_ / 'x.mp4')[1]
    P15.json.dump = lambda *x, **k: None
    sys.argv = ['place15', str(data), str(out), '--lang', a.lang, '--lat', str(a.lat), '--lon', str(a.lon), '--name', a.name, '--iso', 'UZ']
    P15.main(); vp = got[1]
    X = PV.TX[a.lang]; short = a.what == 'seg48'
    v = dict(vp); v['tstep'] = 3
    if short:
        v['hours'] = 48; v['days'] = 2; v['dscale'] = 1.2
        sw = lambda t: t.replace('15 kun', '48 soat').replace('15 дней', '48 часов')
        v['title'] = {a.lang: sw(vp['title'][a.lang])}; v['intro2'] = {a.lang: sw(vp['intro2'][a.lang])}
    else:
        v['dscale'] = 0.4  # 0.24 s a frame = exactly 6 video frames
    PV.FOG = str(data / 'fog.npz') if (data / 'fog.npz').exists() else None
    PV.main(str(data / 'prob.npz'), str(data / 'wx.npz'), str(out), [a.lang], view=v)
    V = PV.CTX['videos'][a.lang]; fr = V['frames']; lo, hi = 9, len(fr) - 1  # without the intro card (9 frames) and the end card
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool: list(pool.imap_unordered(PV.draw, [(a.lang, i) for i in range(lo, hi)], chunksize=2))
    fd = pathlib.Path(V['dir']); sd = out / 'sq'; sd.mkdir(exist_ok=True)
    for n, i in enumerate(range(lo, hi)): shutil.copy(fd / f'{i:04d}.png', sd / f'{n:04d}.png')
    d = fr[lo]['d']
    ff('-framerate', f'{1 / (d * SLOW):.6f}', '-i', str(sd / '%04d.png'), '-vf', 'framerate=fps=25:interp_start=0:interp_end=255:scene=100,format=yuv420p', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', str(out / f'{a.what}.mp4'))
    shutil.rmtree(sd); print('segment', a.what, hi - lo, 'frames', d, 's each', flush=True)


if __name__ == '__main__':
    main()
