"""Reliability scenarios of the film chain (the owner's brief, 24.12.2026): python3 -m pytest -q tools/radar/tests  (or: python3 this file)
  · the main ECMWF server down → the official mirror, the same run, recorded
  · a network error is not «no run»
  · the whole new set or nothing (25.12.2026): one failed film (data, broken MP4, wrong frame count, wrong language/territory/run) → the set fails"""
import datetime as dt, json, pathlib, shutil, subprocess, sys, tempfile, types
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'radar')]
import ifs, live, requests


class Resp:
    def __init__(self, code, text=''): self.status_code, self.text, self.ok = code, text, code == 200


def test_mirror_when_main_down(monkey=None):
    run = dt.datetime(2026, 12, 26, 0); ifs.SOURCE.clear(); seen = []
    def get(u, timeout=60, **k):
        seen.append(u)
        if 'data.ecmwf.int' in u: raise requests.ConnectionError('down')
        return Resp(200, json.dumps({'param': '2t', 'levtype': 'sfc', '_offset': 0, '_length': 10}) + '\n')
    old, sl = requests.get, ifs.time.sleep; requests.get = get; ifs.time.sleep = lambda s: None
    try: idx = ifs._index(run, 3, '0p1')
    finally: requests.get = old; ifs.time.sleep = sl
    assert '2t' in idx and ifs.SOURCE[(run, '0p1')] == ifs.MIRRORS[1], ifs.SOURCE
    assert ifs.url(run, 3, '0p1').startswith(ifs.MIRRORS[1])          # the fields come from the same mirror
    print('✓ main server down → mirror', ifs.MIRRORS[1].split('/')[2])


def test_network_error_is_not_no_run():
    run = dt.datetime(2026, 12, 26, 0)
    def head(u, timeout=40, allow_redirects=True):
        if 'data.ecmwf.int' in u: raise requests.Timeout('slow')
        return Resp(200)
    old, sl = requests.head, live.time.sleep; requests.head = head; live.time.sleep = lambda s: None
    try: assert live.published(run, 360, '0p1') is True
    finally: requests.head = old; live.time.sleep = sl
    print('✓ a timeout of data.ecmwf.int is not «no run» (a mirror confirms the run)')


def make(d, films, run='2026-12-26T00:00Z', lang='uz', terr='uz'):
    d.mkdir(parents=True, exist_ok=True)
    for k, per in films:
        sec = live.SECONDS[per]
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=blue:s=1920x1080:r=30:d={sec}', '-f', 'lavfi', '-i', f'sine=d={sec}',
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                        '-metadata', f'comment=osmon;terr={terr};kind={k};per={per};lang={lang};run={run}', str(d / f'{k}_{per}_uz.mp4')], check=True)
    J = dict(run=run, res='0p1', made=run, films=[dict(kind=k, per=per, steps=1, want=1, gaps_ok=True, acc_ok=True, missing_steps=[], run=run,
                                                         hours=live.NOMINAL[per], frames=int(round(live.SECONDS[per] * 30))) for k, per in films])
    json.dump(J, open(d / 'video.json', 'w'))


def test_whole_set_or_nothing():
    W = pathlib.Path(tempfile.mkdtemp()); films = [('temp', '72h'), ('precip', '72h')]; A = lambda d: live.assemble(d, films, ['uz'], lambda per: live.SECONDS[per])
    make(W / 'ok', films); assert A(W / 'ok') == 0; print('✓ a correct set passes (integrity, codec, 1920×1080, 30 fps, length, frames, sound, identity)')
    make(W / 'a', films); J = json.load(open(W / 'a' / 'video.json')); J['films'][1]['missing_steps'] = [150]; json.dump(J, open(W / 'a' / 'video.json', 'w'))
    assert A(W / 'a') == 1; print('✓ incomplete data in one film → the whole set fails (no mixing)')
    make(W / 'b', films); (W / 'b' / 'temp_72h_uz.mp4').write_bytes(b'broken'); assert A(W / 'b') == 1; print('✓ a broken MP4 → fails')
    make(W / 'c', films, lang='ru'); assert A(W / 'c') == 2; print('✓ a film of the wrong language → fails')
    make(W / 'd', films); J = json.load(open(W / 'd' / 'video.json')); J['films'][0]['run'] = '2026-12-25T12:00Z'; json.dump(J, open(W / 'd' / 'video.json', 'w'))
    assert A(W / 'd') == 1; print('✓ two runs inside one set → fails')
    make(W / 'e', films); J = json.load(open(W / 'e' / 'video.json')); J['films'][0]['hours'] = 48; json.dump(J, open(W / 'e' / 'video.json', 'w'))
    assert A(W / 'e') == 1; print('✓ a short forecast period → fails')
    make(W / 'f', films); J = json.load(open(W / 'f' / 'video.json')); J['films'][0]['frames'] = 700; json.dump(J, open(W / 'f' / 'video.json', 'w'))
    assert A(W / 'f') == 1; print('✓ a wrong frame count → fails')
    shutil.rmtree(W)


if __name__ == '__main__':
    test_mirror_when_main_down(); test_network_error_is_not_no_run(); test_whole_set_or_nothing()
