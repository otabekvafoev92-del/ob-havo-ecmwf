"""The Asia film in two stages (Broadcast 2.0 §6): first the whole of Asia for 7 days, then Central Asia full screen for 7 days.

  python3 tools/world/two_stage.py out [langs]

Joins out/asia/{kind}_7d_{L}.mp4 and out/ca/{kind}_7d_{L}.mp4 (the same encoder settings, each built at half the size) into the Asia film
without re-encoding, keeps the Asia film's identity tag, adds the second stage to out/asia/video.json and removes out/ca."""
import json, pathlib, shutil, subprocess, sys

out = pathlib.Path(sys.argv[1]); langs = (sys.argv[2] if len(sys.argv) > 2 else 'uz').split(',')
A, C = out / 'asia', out / 'ca'
JA, JC = json.load(open(A / 'video.json')), json.load(open(C / 'video.json'))
if JA.get('run') != JC.get('run'): sys.exit(f"two runs: asia {JA.get('run')} · ca {JC.get('run')}")
fc = {(f['kind'], f['per']): f for f in JC['films']}
for f in JA['films']:
    g = fc.get((f['kind'], f['per']))
    if g is None: sys.exit(f"no Central Asia stage for {f['kind']} {f['per']}")
    for L in langs:
        a, b = A / f"{f['kind']}_{f['per']}_{L}.mp4", C / f"{f['kind']}_{f['per']}_{L}.mp4"
        tag = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format_tags=comment', '-of', 'csv=p=0', str(a)], capture_output=True, text=True).stdout.strip()
        lst = A / 'join.txt'; lst.write_text(f"file '{a.resolve()}'\nfile '{b.resolve()}'\n")
        tmp = a.with_name(a.stem + '.join.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', '-metadata', f'comment={tag}', '-movflags', '+faststart', str(tmp)], check=True)
        tmp.replace(a); lst.unlink()
    f['stages'] = [dict(terr='asia', frames=f['frames'], seconds=f['seconds']), dict(terr='ca', frames=g['frames'], seconds=g['seconds'])]
    f['frames'] = f['frames'] + g['frames']; f['seconds'] = round(f['seconds'] + g['seconds'], 1)
    f['mb'] = {L: round((A / f"{f['kind']}_{f['per']}_{L}.mp4").stat().st_size / 1e6, 1) for L in langs}
    f['ca'] = dict(facts=g.get('facts'), caption=g.get('caption'))
json.dump(JA, open(A / 'video.json', 'w'), ensure_ascii=False, indent=1)
shutil.rmtree(C)
print('asia: two stages joined', [(f['kind'], f['seconds'], f['mb']) for f in JA['films']])
