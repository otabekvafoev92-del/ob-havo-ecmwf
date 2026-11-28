"""30-second explainers (tools/explain_topics.json → tools/explain_scene.html), vertical 9:16, uz and ru, calm music.
Usage: python3 tools/explain_video.py OUTDIR [topic_id|auto] [uz,ru]
  auto: the topic of this ISO week (the list in order, round and round) → OUTDIR/explain_<lang>.mp4, OUTDIR/explain.json"""
import base64, io, json, pathlib, subprocess, sys, tempfile, shutil, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
TAG = {'uz': 'Ob-havo nima uchun shunday? · 30 soniya', 'ru': 'Почему погода такая? · 30 секунд'}
MORE = {'uz': 'Kundalik prognoz — kanalda va botda', 'ru': 'Ежедневный прогноз — в канале и боте'}


def qr(url):
    import qrcode
    b = io.BytesIO(); qrcode.make(url, border=1, box_size=12).save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    T = json.load(open(ROOT / 'tools' / 'explain_topics.json', encoding='utf-8'))
    which = sys.argv[2] if len(sys.argv) > 2 else 'auto'
    topic = T[dt.date.today().isocalendar()[1] % len(T)] if which == 'auto' else next(t for t in T if t['id'] == which)
    langs = (sys.argv[3] if len(sys.argv) > 3 else 'uz,ru').split(',')
    from playwright.sync_api import sync_playwright
    import music
    Q = [qr('https://t.me/ObHavo_ECMWF_bot'), qr('https://t.me/osmon_obhavo')]
    for lang in langs:
        L = topic[lang]; tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
            pg.goto((ROOT / 'tools' / 'explain_scene.html').as_uri()); pg.wait_for_timeout(1500)
            n = pg.evaluate('d => window.init(d)', dict(lang=lang, title=L['title'], slides=L['slides'], scene=topic['scene'], tag=TAG[lang], more=MORE[lang], qr=Q))
            for k in range(n):
                pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k:05d}.jpg'), type='jpeg', quality=90)
            br.close()
        music.write(tmp / 'm.wav', music.make_calm(n / 30))
        part = out / f'.explain_{lang}.part.mp4'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%05d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a',
                        '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(part)], check=True)
        part.replace(out / f'explain_{lang}.mp4'); shutil.rmtree(tmp); print(out / f'explain_{lang}.mp4', n / 30, 's', flush=True)
    json.dump({'id': topic['id'], 'uz': topic['uz']['title'], 'ru': topic['ru']['title']}, open(out / 'explain.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
