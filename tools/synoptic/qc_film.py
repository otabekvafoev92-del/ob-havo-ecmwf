"""QC of a full episode: the master timeline (plan.json), the framing, the narration, the numbers, the frames.
  python3 tools/synoptic/qc_film.py DATADIR LANG PLAN.json [FILM.mp4]  → QC_<lang>.json + a printed report; exit 1 if a hard check fails"""
import json, math, pathlib, re, subprocess, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from render import FW, FH, Cam
from film import CY, LAYER, VIEWOF

d = pathlib.Path(sys.argv[1]); lang = sys.argv[2]; PL = json.load(open(sys.argv[3])); film = sys.argv[4] if len(sys.argv) > 4 else None
F = json.load(open(d / 'facts.json')); LN = json.load(open(d / 'base' / 'lines.json')); R = {}; bad = []
fr = PL['frames']; sc = PL['scenes']; fps = PL['fps']
# 1 · the forecast clock: strictly forward and uniform within each scene
mono = []
for s in sc:
    if not s['clk']: continue
    lk = LAYER[s['kind']]; hs = [f['clocks'][lk][2] for f in fr if f['scene'] == s['id'] and lk in f['clocks'] and f['clocks'][lk][1] == s['id']]
    if len(hs) < 3: continue
    dh = np.diff(hs); uni = float(np.max(np.abs(dh - np.median(dh)))) if lk != 'tp' else 0.0
    ok = bool(np.all(dh > 0) and uni < 1e-3) if lk != 'tp' else bool(np.all(dh >= 0))
    mono.append(dict(scene=s['id'], start_h=round(hs[0], 2), end_h=round(hs[-1], 2), per_s=round(float(np.median(dh)) * fps, 2), uniform=ok, reset_marked=s['reset']))
    if not ok: bad.append(f"clock {s['id']}")
R['clock'] = mono
# 2 · titles: never two at once
ov = [f['t'] for f in fr if len(f['titles']) > 1]; R['title_overlap_frames'] = len(ov)
if ov: bad.append(f'titles overlap at {ov[:5]}')
# 3 · framing: Uzbekistan whole inside the safe area while the camera holds over it; clear of the title, the legend and the timeline
SAFE = (30, 205, FW - 30, FH - 125); BOX = dict(title=(34, 96, 834, 196), legend=(FW - 674, 96, FW - 34, 286), timeline=(34, FH - 118, FW - 34, FH - 40))
xs, ys = [], []
for f in fr[::15]:
    if VIEWOF(next(s for s in sc if s['id'] == f['scene'])['kind']) != 'uz' or f['t'] < next(s for s in sc if s['id'] == f['scene'])['t0'] + 5.5: continue
    C = Cam(*f['cam'], cy=CY)
    for l in LN['state']:
        a = np.array(l, float).reshape(-1, 2) / 1000; X, Y, v = C.fwd(a[:, 0], a[:, 1]); xs += list(X[v]); ys += list(Y[v])
if xs:
    bb = (min(xs), min(ys), max(xs), max(ys)); R['uz_bbox_px'] = [round(x) for x in bb]
    inside = bb[0] >= SAFE[0] and bb[1] >= SAFE[1] and bb[2] <= SAFE[2] and bb[3] <= SAFE[3]; R['uz_inside_safe_area'] = bool(inside)
    if not inside: bad.append('Uzbekistan cropped')
    pts = np.stack([xs, ys], 1)
    for nm, (x0, y0, x1, y1) in BOX.items():
        n = int(np.sum((pts[:, 0] > x0) & (pts[:, 0] < x1) & (pts[:, 1] > y0) & (pts[:, 1] < y1))); R[f'uz_border_under_{nm}'] = n
        if n: bad.append(f'border under {nm}')
# 4 · the camera's speed (screen-centre motion, zoom rate) and the hold over Uzbekistan
cam = np.array([f['cam'] for f in fr]); ang = np.hypot(np.diff(cam[:, 0]) * np.cos(np.radians(cam[1:, 1])), np.diff(cam[:, 1])) * fps
zr = np.abs(np.diff(np.log(cam[:, 2]))) * fps; px = ang * np.pi / 180 * cam[1:, 2]
R['camera'] = dict(max_deg_s=round(float(ang.max()), 2), max_screen_px_s=round(float(px.max())), max_zoom_rate_per_s=round(float(zr.max()), 3),
                   accel_max=round(float(np.max(np.abs(np.diff(px))) * fps)), uz_hold_zoom_change=round(float(np.ptp([f['cam'][2] for f in fr if f['t'] > next(s['t0'] for s in sc if VIEWOF(s['kind']) == 'uz') + 5.5])), 3))
if R['camera']['uz_hold_zoom_change'] > 0.5: bad.append('zoom changes over Uzbekistan')
# 5 · the narration fits its scene; the episode is 3–5 minutes
R['duration_s'] = round(PL['total'], 1); R['voice'] = [dict(scene=s['id'], voice_s=round(s['dur'], 1), scene_s=round(s['secs'], 1)) for s in sc]
for s in sc:
    if s['dur'] > s['secs'] - 0.8: bad.append(f"voice longer than scene {s['id']}")
if not 180 <= PL['total'] <= 300: bad.append(f"duration {PL['total']:.0f} s")
# 6 · every number spoken (RU text has digits) exists in the facts (rounded)
S = json.load(open(d / 'script.json'))['scenes']; known = set()
def walk(o):
    if isinstance(o, dict): [walk(v) for v in o.values()]
    elif isinstance(o, list): [walk(v) for v in o]
    elif isinstance(o, (int, float)) and math.isfinite(o): known.update({abs(round(o)), abs(math.floor(o)), abs(math.ceil(o))})
walk(F); known |= {850, 500, 250, 50, 10, 60, 1, 2, 3, 4, 5, 6, 7}
un = []
for s in S:
    for n in re.findall(r'(?<![\w.])\d+(?![\w.])', s['ru']):
        if int(n) not in known: un.append((s['id'], n))
R['numbers_not_in_facts'] = un
if un: bad.append(f'numbers not in facts {un[:5]}')
# 7 · the frames: no jumps (a frame changing far more than its neighbours)
if film:
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).parent / 'qc_motion.py'), film], capture_output=True, text=True); R['motion'] = r.stdout.strip()
    if r.returncode: bad.append('frame jumps')
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,r_frame_rate', '-of', 'json', film], capture_output=True, text=True)
    R['file'] = json.loads(r.stdout or '{}')
R['fails'] = bad
json.dump(R, open(pathlib.Path(sys.argv[3]).parent / f'QC_{lang}.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False, indent=1)[:4000]); sys.exit(1 if bad else 0)
