"""The story's voice (DEMO, evaluation only): every narration line of story.json read by the Uzbek neural voice (edge-tts) and put at its
scene's time; mixed under the film → story_uz_voice.mp4. For the channel the official Azure Speech key is needed (the owner adds it).

  python story_voice.py OUT [--voice uz-UZ-SardorNeural]
"""
import argparse, asyncio, json, pathlib, subprocess


async def say(text, voice, path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate='-6%').save(str(path))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--voice', default='uz-UZ-SardorNeural'); a = ap.parse_args()
    out = pathlib.Path(a.out); J = json.load(open(out / 'story.json')); lines = J.get('narration') or []
    if not lines: print('no narration'); return
    ins, flt = [], []
    for i, ln in enumerate(lines):
        txt = ln['text'].replace('‘', 'ʻ').replace('’', 'ʼ')   # the official letters oʻ gʻ and the tutuq belgisi
        f = out / f'.nar_{i}.mp3'; asyncio.run(say(txt, a.voice, f)); ins += ['-i', str(f)]
        ms = int(ln['t'] * 1000); flt.append(f'[{i + 1}:a]adelay={ms}|{ms},volume=1.6[a{i}]')
    mix = ';'.join(flt) + ';' + ''.join(f'[a{i}]' for i in range(len(lines))) + f'amix=inputs={len(lines)}:normalize=0[v]'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out / 'story_uz.mp4'), *ins, '-filter_complex', mix, '-map', '0:v', '-map', '[v]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', str(out / 'story_uz_voice.mp4')], check=True)
    for f in out.glob('.nar_*.mp3'): f.unlink()
    print('voice', out / 'story_uz_voice.mp4', [l['text'] for l in lines])


if __name__ == '__main__':
    main()
