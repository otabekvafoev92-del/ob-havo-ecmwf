// OSMON PROFESSIONAL WEATHER GRAPHICS · CesiumJS speed test: the film «Tuman — Farg‘ona vodiysi», frame by frame in headless Chrome
// (software WebGL on the GitHub runner), each frame rendered only after its relief tiles are in; JPEG frames → ffmpeg H.264, 30 fps.
import { chromium } from 'playwright';
import { spawn } from 'child_process';
import fs from 'fs';
const [, , url, out, secsArg] = process.argv; const FPS = 30, W = 1920, H = 1080;
const SC = JSON.parse(fs.readFileSync(new URL('./scenario_fog.json', import.meta.url)));
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--disable-gpu-sandbox'] });
const pg = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
pg.on('console', m => { if (/error|warn/i.test(m.type())) console.log('page:', m.text().slice(0, 200)); });
pg.setDefaultTimeout(600000); const t0 = Date.now(); await pg.goto(url); await pg.waitForFunction(() => window.setup); await pg.evaluate(s => window.setup(s), SC);
console.log('setup s', ((Date.now() - t0) / 1000).toFixed(1));
const q5 = t => { t = Math.min(1, Math.max(0, t)); return t < .5 ? 16 * t ** 5 : 1 - (-2 * t + 2) ** 5 / 2; };   // ease in-out quint
const A = { tlon: 64.3, tlat: 40.6, range: 1750e3, pt: -62 }, B = { tlon: 72.0, tlat: 40.45, range: 175e3, pt: -38 };
const T = { open: 4, fly: 6, detail: 8, cards: 6, end: 3 }; const tot = Number(secsArg || 0) || Object.values(T).reduce((a, c) => a + c, 0);
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p',
  '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
const lerp = (a, b, q) => a + (b - a) * q;
let tr = 0, tl = 0; const n = Math.round(tot * FPS);
for (let i = 0; i < n; i++) {
  const t = i / FPS; let f;
  const ph = t < T.open ? 'open' : t < T.open + T.fly ? 'fly' : t < T.open + T.fly + T.detail ? 'detail' : t < T.open + T.fly + T.detail + T.cards ? 'cards' : 'end';
  if (ph === 'open') { const d = t / T.open; f = { ...A, range: A.range * (1 - .02 * d), head: Math.min(1, t / .5) * Math.min(1, (T.open - t) / .4), evl: 1 }; }
  else if (ph === 'fly') { const q = q5((t - T.open) / T.fly); f = { tlon: lerp(A.tlon, B.tlon, q), tlat: lerp(A.tlat, B.tlat, q), range: Math.exp(lerp(Math.log(A.range * .98), Math.log(B.range), q)), pt: lerp(A.pt, B.pt, q), evl: 1 }; }
  else { const s = t - T.open - T.fly, all = T.detail + T.cards + T.end; const d = s / all;
    f = { ...B, range: B.range * (1 - .05 * q5(d) * d), fog: Math.min(1, s / 1.5), evl: 1, cards: ph === 'cards' ? Math.min(1, (s - T.detail) / .5) * Math.min(1, (T.detail + T.cards - s) / .5) : 0 }; }
  const a = Date.now(); const k = await pg.evaluate(x => window.frame(x), f); tr += Date.now() - a;
  const c = Date.now(); const jpg = Buffer.from((await pg.evaluate(() => window.grab())).split(',')[1], 'base64'); tl += Date.now() - c;
  if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once('drain', r));
  if (i % 30 === 0) console.log(`frame ${i}/${n} ${ph} renders ${k} · avg render ${(tr / (i + 1)).toFixed(0)} ms, capture ${(tl / (i + 1)).toFixed(0)} ms`);
  if ([0, 60, 200, 330, 470, 620].includes(i)) fs.writeFileSync(out.replace('.mp4', `_f${i}.jpg`), jpg);
}
ff.stdin.end(); await new Promise(r => ff.on('close', r));
console.log(`TOTAL ${n} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s · per frame ${((Date.now() - t0) / n).toFixed(0)} ms`);
await b.close();
