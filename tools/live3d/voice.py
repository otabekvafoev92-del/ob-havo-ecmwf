"""OSMON LIVE · the demo narration: each line read in Uzbek (Latin), placed at its time, mixed under the film (AAC 48 kHz).
Voice: Microsoft Edge neural voice uz-UZ-SardorNeural (male), clear: natural pitch, a little slower, loudness normalised — only for the demo; the channel needs a licensed
voice (Azure key, Aisha, or our own speaker), as agreed."""
import asyncio, json, pathlib, subprocess, sys
import edge_tts

ONLY = sys.argv[1] == '--only-audio'
args = sys.argv[2:] if ONLY else sys.argv[1:]
if ONLY: meta, out = args[:2]; film = None
else: film, meta, out = args[:3]
M = json.load(open(meta)); tmp = pathlib.Path(out).parent / '.vo'; tmp.mkdir(exist_ok=True)

async def say(i, text):
    t = text.replace('‘', 'ʻ').replace('’', 'ʼ')
    await edge_tts.Communicate(t, 'uz-UZ-SardorNeural', rate='-5%', pitch='-2Hz').save(str(tmp / f'{i}.mp3'))

async def main():
    await asyncio.gather(*[say(i, n['text']) for i, n in enumerate(M['narration'])])
asyncio.run(main())
ins, flt = [], []
for i, n in enumerate(M['narration']):
    ins += ['-i', str(tmp / f'{i}.mp3')]; ms = int(n['t'] * 1000)
    flt.append(f'[{i + (0 if ONLY else 1)}:a]aresample=48000,highpass=f=70,adelay={ms}|{ms},volume=1.6[a{i}]')
mix = ''.join(f'[a{i}]' for i in range(len(M['narration'])))
fc = ';'.join(flt) + f';{mix}amix=inputs={len(M["narration"])}:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000,apad[a]'
if ONLY:
    fc = fc.replace(',apad[a]', '[a]')
    tmpa = str(pathlib.Path(out).with_suffix('.tmp.m4a'))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *ins, '-filter_complex', fc, '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', tmpa], check=True)
    pathlib.Path(tmpa).rename(out); sys.exit(0)
tmpout = str(pathlib.Path(out).with_suffix('.tmp.mp4'))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', film, *ins, '-filter_complex', fc, '-map', '0:v', '-map', '[a]', '-c:v', 'copy',
                '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-shortest', tmpout], check=True)
pathlib.Path(tmpout).rename(out)
