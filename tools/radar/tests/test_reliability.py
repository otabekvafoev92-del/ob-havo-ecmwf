"""Reliability scenarios of the film chain (the owner's brief, 24.12.2026): python3 -m pytest -q tools/radar/tests  (or: python3 this file)
  · the main ECMWF server down → the official mirror, the same run, recorded
  · a network error is not «no run»
  · incomplete data / a failed film → that film's previous correct version; the others new; nothing new → exit 1 (the old set stays)"""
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


def make(d, films, good=True, run='2026-12-26T00:00Z'):
    d.mkdir(parents=True, exist_ok=True)
    for k, per in films:
        sec = live.SECONDS[per]
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=blue:s=1920x1080:r=30:d={sec}', '-f', 'lavfi', '-i', f'sine=d={sec}',
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(d / f'{k}_{per}_uz.mp4')], check=True)
    J = dict(run=run, res='0p1', made=run, films=[dict(kind=k, per=per, steps=1, want=1, gaps_ok=True, acc_ok=True, missing_steps=[], run=run) for k, per in films])
    json.dump(J, open(d / 'video.json', 'w'))


def test_failed_film_keeps_previous():
    W = pathlib.Path(tempfile.mkdtemp()); films = [('temp', '72h'), ('precip', '72h')]
    make(W / 'prev', films, run='2026-12-25T12:00Z'); make(W / 'new', films)
    J = json.load(open(W / 'new' / 'video.json')); J['films'][1]['missing_steps'] = [150]; json.dump(J, open(W / 'new' / 'video.json', 'w'))   # incomplete data in one film
    live.assemble(W / 'new', W / 'prev', films, ['uz'], lambda per: live.SECONDS[per])
    out = {(f['kind'], f['per']): f for f in json.load(open(W / 'new' / 'video.json'))['films']}
    assert not out[('temp', '72h')].get('fallback') and out[('precip', '72h')]['fallback'] and out[('precip', '72h')]['run'] == '2026-12-25T12:00Z'
    print('✓ incomplete data in one film → that film\'s previous version (run 25.12 12 UTC), the other film new')
    (W / 'new2').mkdir(); make(W / 'new2', films); (W / 'new2' / 'temp_72h_uz.mp4').write_bytes(b'broken'); (W / 'new2' / 'precip_72h_uz.mp4').unlink()
    try: live.assemble(W / 'new2', W / 'prev', films, ['uz'], lambda per: live.SECONDS[per]); assert False, 'should stop'
    except SystemExit as e: assert e.code == 1
    print('✓ every new film broken → exit 1: the published set stays as it is')
    shutil.rmtree(W)


if __name__ == '__main__':
    test_mirror_when_main_down(); test_network_error_is_not_no_run(); test_failed_film_keeps_previous()
