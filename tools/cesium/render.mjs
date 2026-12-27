// OSMON PROFESSIONAL WEATHER GRAPHICS · CesiumJS film «Tuman — Farg‘ona vodiysi», frame by frame in headless Chrome (software WebGL).
// FAST: rendered at RW (1280×720 by default, scaled to 1920×1080 by ffmpeg), no MSAA, the tiles of the whole flight loaded in a warm-up
// pass, and a frame range per job so several runners render parts of the film at the same time (joined losslessly afterwards).
//   node render.mjs URL OUT.mp4 [SECONDS] [I0-I1]
import { chromium } from 'playwright';
import { spawn } from 'child_process';
import fs from 'fs';
const [, , url, out, secsArg, rangeArg] = process.argv; const FPS = 30; const W = +(process.env.RW || 1280), H = Math.round(W * 9 / 16);
const SC = JSON.parse(fs.readFileSync(new URL('./scenario_fog.json', import.meta.url)));
const q5 = t => { t = Math.min(1, Math.max(0, t)); return t < .5 ? 16 * t ** 5 : 1 - (-2 * t + 2) ** 5 / 2; };   // ease in-out quint
const lerp = (a, b, q) => a + (b - a) * q;
const A = { tlon: 64.3, tlat: 40.6, range: 1750e3, pt: -62 }, B = { tlon: 72.0, tlat: 40.45, range: 175e3, pt: -38 };
const T = { open: 4, fly: 6, detail: 8, cards: 6, end: 3 };
const tot = Number(secsArg || 0) || Object.values(T).reduce((a, c) => a + c, 0), n = Math.round(tot * FPS);
const [i0, i1] = rangeArg ? rangeArg.split('-').map(Number) : [0, n];
function shot(i) {
  const t = i / FPS;
  const ph = t < T.open ? 'open' : t < T.open + T.fly ? 'fly' : t < T.open + T.fly + T.detail ? 'detail' : t < T.open + T.fly + T.detail + T.cards ? 'cards' : 'end';
  if (ph === 'open') return { ph, ...A, range: A.range * (1 - .02 * q5(t / T.open) * (t / T.open)), head: Math.min(1, t / .5) * Math.min(1, (T.open - t) / .4) };
  if (ph === 'fly') { const q = q5((t - T.open) / T.fly); return { ph, tlon: lerp(A.tlon, B.tlon, q), tlat: lerp(A.tlat, B.tlat, q), range: Math.exp(lerp(Math.log(A.range * .98), Math.log(B.range), q)), pt: lerp(A.pt, B.pt, q) }; }
  const s = t - T.open - T.fly, all = T.detail + T.cards + T.end, d = s / all;
  return { ph, ...B, range: B.range * (1 - .05 * q5(d) * d), fog: Math.min(1, s / 1.5), cards: ph === 'cards' ? Math.min(1, (s - T.detail) / .5) * Math.min(1, (T.detail + T.cards - s) / .5) : 0 };
}
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--disable-gpu-sandbox'] });
const pg = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 }); pg.setDefaultTimeout(600000);
pg.on('console', m => { if (/error/i.test(m.type())) console.log('page:', m.text().slice(0, 200)); });
const t0 = Date.now(); await pg.goto(url); await pg.waitForFunction(() => window.setup); await pg.evaluate(s => window.setup(s), SC);
console.log('setup s', ((Date.now() - t0) / 1000).toFixed(1));
for (let i = i0; i < i1; i += 20) await pg.evaluate(x => window.frame(x), shot(i));     // warm-up: the tiles of this part of the flight
const tw = Date.now(); console.log('warm-up s', ((tw - t0) / 1000).toFixed(1));
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(FPS), '-i', '-', '-vf', 'scale=1920:1080:flags=lanczos',
  '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
let tr = 0, tl = 0;
for (let i = i0; i < i1; i++) {
  const f = shot(i);
  const a = Date.now(); const k = await pg.evaluate(x => window.frame(x), f); tr += Date.now() - a;
  const c = Date.now(); const jpg = Buffer.from((await pg.evaluate(() => window.grab())).split(',')[1], 'base64'); tl += Date.now() - c;
  if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once('drain', r));
  const j = i - i0 + 1; if (j % 30 === 1) console.log(`frame ${i} ${f.ph} renders ${k} · avg render ${(tr / j).toFixed(0)} ms, capture ${(tl / j).toFixed(0)} ms`);
  if ([0, 60, 200, 330, 470, 620].includes(i)) fs.writeFileSync(out.replace('.mp4', `_f${i}.jpg`), jpg);
}
ff.stdin.end(); await new Promise(r => ff.on('close', r));
console.log(`TOTAL frames ${i0}-${i1} in ${((Date.now() - t0) / 1000).toFixed(0)} s (frames ${((Date.now() - tw) / 1000).toFixed(0)} s, ${((Date.now() - tw) / (i1 - i0)).toFixed(0)} ms each)`);
await b.close();
