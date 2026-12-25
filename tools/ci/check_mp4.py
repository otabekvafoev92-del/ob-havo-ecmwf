"""Every film before it replaces the published one (the owner, 25.12.2026): python3 tools/ci/check_mp4.py out/*.mp4
decodes whole without an error · H.264 · even width/height · frame count = duration × fps (±2) · at least 3 s · under 20 MB (Telegram by URL).
Exit 1 on any problem: the workflow stops before the push, the published files stay, the build retries."""
import json, pathlib, subprocess, sys

def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                        'stream=codec_name,width,height,r_frame_rate,nb_read_packets:format=duration', '-of', 'json', str(p)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr.strip()[:200])
    j = json.loads(r.stdout); return j['streams'][0], float(j['format']['duration'])

bad = []
files = [pathlib.Path(a) for a in sys.argv[1:] if pathlib.Path(a).exists()]
for p in files:
    try:
        s, sec = probe(p); n, d = map(int, s['r_frame_rate'].split('/')); fps = n / d; frames = int(s['nb_read_packets'])
        if s['codec_name'] != 'h264': bad.append(f'{p.name}: codec {s["codec_name"]}')
        if s['width'] % 2 or s['height'] % 2: bad.append(f'{p.name}: {s["width"]}×{s["height"]}')
        if sec < 3: bad.append(f'{p.name}: {sec:.1f} s')
        if abs(frames - sec * fps) > 2 + 0.02 * frames: bad.append(f'{p.name}: {frames} frames for {sec:.1f} s at {fps:g} fps')
        if p.stat().st_size >= 20e6: bad.append(f'{p.name}: {p.stat().st_size / 1e6:.1f} MB')
        dec = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-f', 'null', '-'], capture_output=True, text=True)
        if dec.returncode or dec.stderr.strip(): bad.append(f'{p.name}: decode errors {dec.stderr.strip()[:120]}')
        print(f'{p.name}: {s["width"]}×{s["height"]} {fps:g} fps {frames} frames {sec:.1f} s {p.stat().st_size / 1e6:.1f} MB', flush=True)
    except Exception as ex: bad.append(f'{p.name}: {ex}')
for b in bad: print('::error::' + b, flush=True)
print(f'{len(files)} films checked, {len(bad)} problems', flush=True)
sys.exit(1 if bad else 0)
