"""The 3-hour step check of a film (the owner, 29.12.2026) — a film that fails any check is not ready.
  python3 tools/radar/qc_steps.py FILM.mp4 FRAMES.csv KIND PER  → prints the report (JSON), exit 1 on any failure
1 neighbouring model steps 3 h apart (a slot the model lacks is listed as «held»)   2 header = map = chart time in every frame
3 the map does not change inside a step (temperature, precipitation, cloud: pixels; wind: the field id — only the particles move)
4 the whole period: 72 h → 25 states / 24 intervals, 7 d → 57 / 56, 14 d → 113 / 112   5 no hourly time (only 00, 03 … 21 UTC)
6 no jump of the picture except at a step change   7 1920 × 1080, 30 fps   9 one run, one source in every frame"""
import csv, datetime as dt, json, sys
import cv2, numpy as np
film, rep, kind, per = sys.argv[1:5]
R = list(csv.DictReader(open(rep))); out = {}; fail = []
T = lambda x: dt.datetime.strptime(x, '%Y-%m-%dT%H:%MZ')
steps = []
for r in R:
    if not steps or steps[-1][0] != r['step_index']: steps.append((r['step_index'], r['valid_utc'], r['slot'], r['field_id']))
d = [(T(b[1]) - T(a[1])).total_seconds() / 3600 for a, b in zip(steps, steps[1:])]
out['1_step_hours'] = sorted(set(d)); (set(d) == {3.0}) or fail.append('1: steps not 3 h apart')
out['1_held_slots'] = [s[1] for s in steps if s[2] != 'model']
bad2 = [r['frame'] for r in R if not (r['valid_utc'] == r['header_utc'] == r['chart_utc'])]; out['2_time_mismatch_frames'] = len(bad2); bad2 and fail.append('2: header/map/chart differ')
fid = {}
for r in R: fid.setdefault(r['step_index'], set()).add(r['field_id'])
out['3_field_ids_per_step'] = max(len(v) for v in fid.values()); out['3_field_ids_per_step'] == 1 or fail.append('3: field changes inside a step')
need = {'48h': 16, '72h': 24, '7d': 56, '14d': 112}[per] + (0 if kind == 'precip' else 1)
out['4_states'] = f'{len(steps)} of {need}'; len(steps) == need or fail.append(f'4: {len(steps)} states, {need} needed')
hr = [s[1] for s in steps if T(s[1]).hour % 3 or T(s[1]).minute]; out['5_off_grid_times'] = hr; hr and fail.append('5: time off the 3-hour grid')
cap = cv2.VideoCapture(film); W, H, fps = int(cap.get(3)), int(cap.get(4)), cap.get(5); out['7_video'] = f'{W}x{H} {fps:g} fps'
(W, H, round(fps)) == (1920, 1080, 30) or fail.append('7: not 1920x1080 30 fps')
bound = {int(r['frame']) for a, r in zip(R, R[1:]) if a['step_index'] != r['step_index']}
prev = None; i = 0; allin = []; inside = []
while True:
    ok, f = cap.read()
    if not ok: break
    g = cv2.cvtColor(cv2.resize(f, (480, 270), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)[35:200]   # the map band
    if prev is not None:
        dd = float(np.mean(np.abs(g - prev)))
        if i not in bound: inside.append(dd)
        if i not in bound: allin.append((i, dd))
    prev = g; i += 1
base = float(np.median([x for _, x in allin])) if allin else 0.0
lim = 6.0 if kind != 'wind' else max(6.0, 3.0 * base)   # wind: the moving particles set the frame-to-frame level; a jump is 3× that
jumps = [(j, round(x, 2)) for j, x in allin if x > lim]; out['6_jump_limit'] = round(lim, 2)
out['3_pixel_change_inside_steps'] = dict(median=round(float(np.median(inside)), 3), max=round(float(np.max(inside)), 3)) if inside else None
if kind != 'wind' and inside and np.max(inside) > 2.5: fail.append('3: the map moves inside a step')   # encoder noise stays near 1 (keyframes); a moved field is far larger
out['6_jumps_outside_step_changes'] = jumps[:20]; jumps and fail.append('6: a jump inside a step')
out['9_runs'] = sorted({r['run_utc'] for r in R}); out['9_models'] = sorted({r['model'] for r in R}); (len(out['9_runs']) == 1 and len(out['9_models']) == 1) or fail.append('9: more than one run/source')
out['frames'] = i; out['failed'] = fail; out['ready'] = not fail
print(json.dumps(out, ensure_ascii=False)); sys.exit(1 if fail else 0)
