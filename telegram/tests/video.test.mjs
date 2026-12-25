// The Osmon films (24.12.2026): Uzbekistan → Temperature / Precipitation / Cloud → 72 soatlik / 7 kunlik / 14 kunlik prognoz → the film of
// the last correct ECMWF run (branch radar-live), its run in the caption; Telegram's copy (file_id) reused until a new run arrives.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { d1, member5 } from './d1.mjs';
import { menu, onCallback, FILES, ULAYERS, PERIODS, LANGS, T, filmCaption, tgLen } from '../worker.js';

const calls = []; let have = new Set(), meta = null, fid = null, n = 0, ecDown = false;
let ghApi = null;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (o.method === 'HEAD') return { ok: have.has(url.split('?')[0]) };
  if (url.includes('video.json') || (url.includes('githubusercontent') && /\.json/.test(url))) return { ok: !!meta, json: async () => meta };
  if (url.includes('data.ecmwf.int') && ecDown) throw new Error('connect ETIMEDOUT');   // the main ECMWF server unreachable (scenario)
  if (url.includes('api.github.com') && ghApi) { const r = ghApi(url); if (r) return { ok: true, status: 200, json: async () => r }; }
  if (url.includes('api.github.com')) { calls.push({ m: 'dispatch', body: JSON.parse(o.body || '{}'), url }); return { ok: true, status: 204, json: async () => ({}) }; }
  const m = url.split('/').pop(), body = JSON.parse(o.body || '{}'); calls.push({ m, body });
  return { json: async () => ({ ok: true, result: { message_id: 7, ...(m === 'sendVideo' && typeof body.video === 'string' && body.video.startsWith('http') ? { video: { file_id: fid = `F${++n}` } } : {}) } }) };
};
const { D1 } = d1(member5()); const env = { BOT_TOKEN: 'x', DB: D1 };
const cb = data => ({ id: '1', data, from: { language_code: 'ru' }, message: { chat: { id: 5 }, message_id: 9 } });
const vid = () => calls.find(c => c.m === 'sendVideo');
const M1 = { run: '2026-12-24T00:00Z', res: '0p1', made: '2026-12-24T09:41Z' }, M2 = { run: '2026-12-24T12:00Z', res: '0p1', made: '2026-12-24T21:35Z' };

test('Uzbekistan: Temperature, Precipitation, Cloud buttons; each → the three periods with the owner\'s names', () => {
  const want = { uz: ['🎬 72 soatlik prognoz', '🎬 7 kunlik prognoz', '🎬 14 kunlik prognoz'], ru: ['🎬 Прогноз на 72 часа', '🎬 Прогноз на 7 дней', '🎬 Прогноз на 14 дней'] };
  for (const L of LANGS) {
    const d = menu(L, 'terr', 'uz').kb.flat().map(x => x.callback_data);
    for (const l of ULAYERS) {
      assert.ok(d.includes(`l:${L}:uz:${l}`), `${L} ${l}`);
      const m = menu(L, 'layer', 'uz', l); assert.deepEqual(m.kb.slice(0, 2).flat().map(x => x.text), want[L]);
      assert.ok(m.text.includes(T[L].wlayer[l]));
    }
  }
});

test('all 9 films, for Uzbek and Russian users alike: the right file, streaming, Back to its layer, the run in the caption', async () => {
  meta = M1;
  for (const L of LANGS) for (const l of ULAYERS) for (const per of PERIODS) {
    const url = FILES.film(l, per); assert.ok(url.endsWith(`/radar-live/uz/${l}_${per}_uz.mp4`));   // one Uzbek film for both languages
    have = new Set([url]); calls.length = 0; await onCallback(env, cb(`l:${L}:uz:${l}`)); assert.ok(calls.some(c => c.m === 'editMessageText'));
    calls.length = 0; await onCallback(env, cb(`v:${L}:uz:${l}:${per}`));
    const v = vid(); assert.ok(v, `${L} ${l} ${per}`); assert.ok(v.body.video.startsWith(url + '?v=2026-12-24T00:00Z_2026-12-24T09:41Z') || (L === 'ru' && /^F\d+$/.test(v.body.video)));   // ru reuses the Uzbek film's Telegram copy
    assert.equal(v.body.supports_streaming, true); assert.equal(v.body.reply_markup.inline_keyboard[0][0].callback_data, `l:${L}:uz:${l}`);
    assert.ok(!/hisob \d|прогон \d/.test(v.body.caption) && v.body.caption.includes('ECMWF IFS 0,1°'), v.body.caption);   // the run: admin panel only (25.12.2026)
    assert.ok(!/undefined|NaN/.test(v.body.caption));
  }
});

test('the cache: the same run → Telegram\'s copy (no download); a new run → the new file once, then its copy', async () => {
  meta = M1; const url = FILES.film('precip', '7d'); have = new Set([url]);
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); const v1 = vid().body.video, f1 = v1.startsWith('http') ? fid : v1;   // downloaded now or earlier
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); assert.equal(vid().body.video, f1);
  meta = M2; calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d'));
  assert.ok(vid().body.video.startsWith(url + '?v=2026-12-24T12:00Z')); assert.ok(!/hisob \d/.test(vid().body.caption));
  const f2 = fid; assert.notEqual(f2, f1);
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); assert.equal(vid().body.video, f2);
});

test('a failed rebuild: the last correct films stay, with their own run; no film at all → the «not ready» note', async () => {
  meta = M1; have = new Set([FILES.film('cloud', '14d')]); calls.length = 0; await onCallback(env, cb('v:ru:uz:cloud:14d'));
  assert.ok(!/прогон \d/.test(vid().body.caption));
  have = new Set(); meta = null; calls.length = 0; await onCallback(env, cb('v:ru:uz:temp:72h'));
  assert.ok(!vid()); assert.equal(calls.at(-1).body.text, T.ru.none);
});

test('captions in both languages', () => {
  assert.equal(filmCaption('uz', 'cloud', '14d', M1), '<b>🇺🇿 O‘zbekiston · Bulutlilik · 14 kunlik prognoz</b>\n<i>ECMWF IFS 0,1°</i>\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot');
  assert.equal(filmCaption('ru', 'temp', '72h', { ...M2, res: '0p25' }), '<b>🇺🇿 Узбекистан · Температура · Прогноз на 72 часа</b>\n<i>ECMWF IFS 0,25°</i>\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot');
});

test('the schedule: after each 00 / 12 UTC run; one dataset; nothing replaced unless all 9 films pass', () => {
  const y = fs.readFileSync(new URL('../../.github/workflows/radar.yml', import.meta.url), 'utf8');
  assert.ok(y.includes("cron: '50 8,10,12 * * *'") && y.includes("cron: '50 20,22,0 * * *'"));
  assert.equal((y.match(/fetch\.py/g) || []).length, 1); assert.ok(y.includes('--langs uz') && !y.includes('--langs uz,ru'));
  assert.ok(y.indexOf('live.py validate') < y.indexOf('git push') && y.indexOf('live.py check') < y.indexOf('fetch.py'));
});

test('the channel: the daily plan in order, once, Uzbek film, caption uz then ru from the film\'s facts, buttons; stale runs never posted', async () => {
  const { postFilms, filmSlot, postCaption, postButtons, FILM_PLAN } = await import('../worker.js');
  const at = (d, hm) => Date.parse(`${d}T${hm}:00Z`) - 5 * 3600e3;   // Tashkent time
  const ids = (d, hm) => filmSlot(at(d, hm)).map(p => p.id);
  assert.deepEqual(ids('2026-12-25', '08:55'), []); assert.deepEqual(ids('2026-12-25', '09:00'), ['uz_cloud']); assert.deepEqual(ids('2026-12-25', '09:40'), ['uz_temp']);
  assert.deepEqual(ids('2026-12-25', '10:20'), ['uz_precip']); assert.deepEqual(ids('2026-12-25', '11:00'), ['world_temp']); assert.deepEqual(ids('2026-12-25', '11:20'), ['world_precip']);
  assert.deepEqual(ids('2026-12-25', '11:40'), ['europe_temp']); assert.deepEqual(ids('2026-12-25', '12:00'), ['europe_precip']); assert.deepEqual(ids('2026-12-25', '12:20'), ['asia_temp']); assert.deepEqual(ids('2026-12-25', '12:40'), ['asia_precip']);
  // Sunday 27.12.2026: Europe precipitation 11:55, Uzbekistan 14 days 12:00 / 12:02
  assert.deepEqual(ids('2026-12-27', '11:55'), ['europe_temp', 'europe_precip_sun']); assert.deepEqual(ids('2026-12-27', '12:00'), ['europe_precip_sun', 'uz_precip_14d']);
  assert.deepEqual(ids('2026-12-27', '12:02'), ['europe_precip_sun', 'uz_precip_14d', 'uz_temp_14d']); assert.ok(!ids('2026-12-27', '12:00').includes('europe_precip'));
  const S = { first: '2026-12-24T21:00Z', last: '2026-12-27T18:00Z', groups: { tash: { min: -6.2, max: 4.1, sum: 3.4, mean: 70 }, east: { min: -8, max: 2, sum: 6.1, mean: 80 }, centre: { min: -3, max: 7, sum: 0.4, mean: 40 }, south: { min: 0, max: 11, sum: 0, mean: 20 }, north: { min: -12, max: -1, sum: 1, mean: 60 } },
    days: { '2026-12-25': [-6, 3], '2026-12-26': [-3, 4], '2026-12-27': [-5, 9] }, change: { day: '2026-12-27', dmax: 5 }, frost_first: '2026-12-25T00:00Z', snow_share: 0.7, wettest: ['2026-12-26', 2.4] };
  const M = { run: '2026-12-24T12:00Z', res: '0p1', made: '2026-12-24T21:30Z', films: ['temp', 'precip', 'cloud'].map(k => ({ kind: k, per: '72h', sum: { ...S, kind: k } })) };
  const ct = postCaption('uz', 'temp', '72h', M), cp = postCaption('uz', 'precip', '72h', M), cc = postCaption('uz', 'cloud', '72h', M);
  for (const c of [ct, cp, cc]) { assert.ok(tgLen(c) <= 1024, tgLen(c)); assert.ok(c.indexOf('O‘zbekiston') < c.indexOf('Узбекистан')); assert.ok(c.includes('<blockquote>') && !/hisob \d|прогон \d/.test(c) && c.includes('@osmon_obhavo')); }
  assert.ok(ct.includes('Eng sovuq shimolda: <b>−12°C</b>') && ct.includes('Холоднее всего на севере: до <b>−12°C</b>') && ct.includes('25–27-dekabr, 2026-yil'));
  assert.ok(cp.includes('Farg‘ona vodiysida: <b>6,1 mm</b>') && cp.includes('asosan qor')); assert.ok(cc.includes('o‘rtacha <b>80%</b>'));
  assert.notEqual(ct.split('\n')[2], cp.split('\n')[2]);   // no two forecasts with the same text
  const B = postButtons(FILM_PLAN[0]).flat(); assert.deepEqual(B.map(x => x.text), ['📅 7 kunlik prognoz', '📅 14 kunlik prognoz', '🔔 Bildirishnomalarni olish']);
  assert.ok(B[0].url.endsWith('?start=f_uz_cloud_7d') && B[1].url.endsWith('?start=f_uz_cloud_14d') && B[2].url.endsWith('?start=sub_precip'));
  meta = M; have = new Set(['cloud', 'temp', 'precip'].map(l => FILES.film(l, '72h')));
  const day = '2026-12-25'; calls.length = 0;
  assert.equal(await postFilms(env, at(day, '09:02')), 'posted'); const v = calls.find(x => x.m === 'sendVideo');
  assert.ok(v.body.video.includes('/radar-live/uz/cloud_72h_uz.mp4')); assert.equal(v.body.chat_id, -1005868797289); assert.equal(v.body.reply_markup.inline_keyboard[0].length, 2);
  assert.equal(await postFilms(env, at(day, '09:12')), 'uz_cloud: already');
  assert.equal(await postFilms(env, at(day, '09:42')), 'posted'); assert.equal(await postFilms(env, at(day, '10:22')), 'posted');
  assert.ok((await postFilms(env, at(day, '11:02'))).endsWith('world_temp: world paused'));   // the world posts wait for the owner
  meta = { ...M, run: '2026-12-23T12:00Z', made: '2026-12-26T01:00Z' }; calls.length = 0;      // a fresh rebuild of an old run is not fresh
  assert.equal(await postFilms(env, at('2026-12-26', '09:02')), 'uz_cloud: waiting for 2026-12-25T12:00Z');   // a late build: the post waits for the fresh run
  assert.equal(await postFilms(env, at('2026-12-26', '13:02')), 'uz_cloud: technical note');   // still nothing after 4 h, older than 60 h: no old film as new — a technical note
  assert.ok(!calls.some(x => x.m === 'sendVideo' && x.body.chat_id === -1005868797289)); assert.ok(calls.some(x => x.m === 'sendMessage' && x.body.chat_id === -1005868797289 && /Texnik kechikish/.test(x.body.text)));
  meta = { ...M, run: '2026-12-25T00:00Z', made: '2026-12-26T02:00Z', films: M.films.map(f => ({ ...f, caption: '🌡 <b>Matn</b>\n<i>hisob 00 UTC</i>', text_problems: [] })) }; calls.length = 0;
  assert.equal(await postFilms(env, at('2026-12-26', '13:42')), 'posted');   // 4 h after 09:40, 33 h old: the last correct set, said plainly, with the build's own text
  const c2 = calls.find(x => x.m === 'sendVideo').body.caption; assert.ok(c2.startsWith('🌡 <b>Matn</b>') && /kechikmoqda/.test(c2) && /задерживается/.test(c2));
});

test('the bot: world / Europe / Asia → temperature, precipitation, cloud → the 7-day film at once; a post\'s deep link → that film', async () => {
  const W = await import('../worker.js');
  for (const L of LANGS) for (const terr of ['world', 'europe', 'asia']) {
    const d = menu(L, 'terr', terr).kb.flat().map(x => x.callback_data);
    for (const l of ['temp', 'precip', 'cloud']) {
      assert.ok(d.includes(`W:${L}:${terr}:${l}`)); have = new Set([W.FILES.wfilm(terr, l, L)]); meta = { run: '2026-12-24T00:00Z', made: '2026-12-24T12:00Z' };
      calls.length = 0; await onCallback(env, cb(`W:${L}:${terr}:${l}`)); const v = vid(); assert.ok(v && (v.body.video.includes(`/world-live/${terr}/${l}_7d_uz.mp4`) || (L === 'ru' && /^F\d+$/.test(v.body.video))), `${L} ${terr} ${l}`);   // ru: the same Uzbek film (Telegram's copy)
      if (L === 'ru') assert.ok(!/_ru\.mp4/.test(v.body.video));
    }
  }
  const { onMessage } = W; have = new Set([W.FILES.film('temp', '14d')]); meta = { run: '2026-12-24T00:00Z', made: '2026-12-24T12:00Z' };
  calls.length = 0; await onMessage(env, { chat: { id: 5, type: 'private' }, from: { id: 5, first_name: 'A', language_code: 'uz' }, text: '/start f_uz_temp_14d', message_id: 3 });
  if (!vid()) { calls.length = 0; await onCallback(env, cb('L:uz')); }   // a user without a saved language picks it first; the film follows
  const v = vid(); assert.ok(v && v.body.video.includes('/radar-live/uz/temp_14d_uz.mp4'), JSON.stringify(calls.map(c => c.m)));
});

test('reliability: ECMWF delay, main server down (mirror), restart without duplicates', async () => {
  const W = await import('../worker.js'); const now = Date.parse('2026-12-26T10:00:00Z'); env.GH_DISPATCH = 't';
  // 1. a new 00 UTC run on a MIRROR while data.ecmwf.int does not answer → the build is started once, the mirror is recorded
  ecDown = true; meta = { run: '2026-12-25T12:00Z', made: '2026-12-25T21:00Z', films: [] };
  have = new Set(['https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/20261226/00z/ifs/0p1/oper/20261226000000-360h-oper-fc-sfc.index']);
  calls.length = 0; const r1 = await W.ecmwfWatch(env, now); assert.ok(/uz 2026-12-26T00:00Z → radar.yml ✓/.test(r1), r1);
  assert.equal(calls.filter(c => c.m === 'dispatch').length, 1);
  calls.length = 0; await W.ecmwfWatch(env, now + 600e3); assert.equal(calls.filter(c => c.m === 'dispatch').length, 0);   // not twice for the same run
  ecDown = false;
  // 2. a delayed run: the owner is told (once) after 30 h
  await env.DB.prepare("INSERT OR REPLACE INTO meta (k, v) VALUES ('admin', '111')").run();
  meta = { run: '2026-12-24T12:00Z', made: '2026-12-25T00:00Z', films: [] }; calls.length = 0;
  assert.equal(await W.runWatch(env, Date.parse('2026-12-25T19:00:00Z')), 'uz late'); assert.ok(calls.some(c => c.m === 'sendMessage' && /Задержка прогона ECMWF/.test(c.body.text)));
  calls.length = 0; await W.runWatch(env, Date.parse('2026-12-25T19:10:00Z')); assert.ok(!calls.some(c => c.m === 'sendMessage'));
  // 3. a restart of the bot (the worker starts again: only D1 remains) — a post already out is not sent again
  const M = { run: '2026-12-26T12:00Z', res: '0p1', made: '2026-12-26T21:00Z', films: ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h', sum: { first: '2026-12-27T00:00Z', last: '2026-12-29T21:00Z' } })) };
  meta = M; have = new Set(['cloud', 'temp', 'precip'].map(l => FILES.film(l, '72h'))); const at = hm => Date.parse(`2026-12-27T${hm}:00Z`) - 5 * 3600e3;
  calls.length = 0; assert.equal(await W.postFilms(env, at('09:01')), 'posted');
  const W2 = await import('../worker.js?restart'); assert.equal(await W2.postFilms(env, at('09:11')), 'uz_cloud: already');
});

test('bot reply under a film: the full text in the user language, else the short caption', async () => {
  const { botFilmText } = await import('../worker.js');
  const run = '2026-12-24T00:00Z', now = Date.parse('2026-12-24T12:00Z');
  const M = { run, films: [{ kind: 'precip', per: '14d', captions: { uz: 'UZ matn', ru: 'RU текст' }, captions_problems: { uz: [], ru: [] } },
    { kind: 'temp', per: '7d', captions: { uz: 'x', ru: 'y' }, captions_problems: { uz: [], ru: ['length 1100'] } }] };
  assert.equal(botFilmText('ru', M, 'precip', '14d', 'SHORT', now), 'RU текст');
  assert.equal(botFilmText('uz', M, 'precip', '14d', 'SHORT', now), 'UZ matn');
  assert.equal(botFilmText('ru', M, 'temp', '7d', 'SHORT', now), 'SHORT');      // failed its check
  assert.equal(botFilmText('uz', M, 'temp', '7d', 'SHORT', now), 'x');
  assert.equal(botFilmText('ru', M, 'cloud', '72h', 'SHORT', now), 'SHORT');    // an old set without texts
  assert.equal(botFilmText('ru', null, 'cloud', '72h', 'SHORT', now), 'SHORT');
  assert.match(botFilmText('ru', M, 'precip', '14d', 'SHORT', Date.parse('2026-12-25T06:00Z')), /задерживается/);
});

test('a late build: the posts wait for the fresh checked set and go out the same day, in order, one at a time, once', async () => {
  const W = await import('../worker.js?late'); const at = hm => Date.parse(`2026-12-28T${hm}:00Z`) - 5 * 3600e3;
  await env.DB.prepare("INSERT OR REPLACE INTO meta (k, v) VALUES ('admin', '111')").run();
  const films = ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h', sum: { first: '2026-12-28T00:00Z', last: '2026-12-30T21:00Z' } }));
  have = new Set(['cloud', 'temp', 'precip'].map(l => FILES.film(l, '72h')));
  meta = { run: '2026-12-27T00:00Z', res: '0p1', made: '2026-12-27T10:00Z', films }; calls.length = 0;
  assert.equal(await W.postFilms(env, at('09:00')), 'uz_cloud: waiting for 2026-12-27T12:00Z');
  assert.ok(calls.some(c => c.m === 'sendMessage' && /ещё не собран/.test(c.body.text)));   // the admin is told once
  assert.equal(await W.postFilms(env, at('09:40')), 'uz_cloud: waiting for 2026-12-27T12:00Z');   // uz_temp does not jump the queue
  meta = { run: '2026-12-27T12:00Z', res: '0p1', made: '2026-12-28T05:10Z', films }; calls.length = 0;   // the late build passed its checks
  assert.equal(await W.postFilms(env, at('10:30')), 'posted'); assert.ok(calls.find(c => c.m === 'sendVideo').body.video.includes('cloud_72h'));
  calls.length = 0; assert.equal(await W.postFilms(env, at('10:40')), 'posted'); assert.ok(calls.find(c => c.m === 'sendVideo').body.video.includes('temp_72h'));
  calls.length = 0; assert.equal(await W.postFilms(env, at('10:50')), 'posted'); assert.ok(calls.find(c => c.m === 'sendVideo').body.video.includes('precip_72h'));
  calls.length = 0; await W.postFilms(env, at('11:00')); assert.ok(!calls.some(c => c.m === 'sendVideo' && /_72h_/.test(c.body.video)));   // never twice
});

test('builds: a failed build retries itself; the FINAL failure (4th try) is told to the admin once, with the reason, time, link, last success', async () => {
  const W = await import('../worker.js?builds'); env.GH_DISPATCH = 't'; const now = Date.parse('2026-12-25T06:00:00Z');
  await env.DB.prepare("INSERT OR REPLACE INTO meta (k, v) VALUES ('admin', '111')").run();
  const run = (id, t, a, st, c) => ({ id, display_title: `Video · schedule · attempt ${a}`, status: st, conclusion: c, html_url: `https://github.com/x/actions/runs/${id}`, created_at: t, updated_at: t });
  let radar = [run(3, '2026-12-25T05:40:00Z', 2, 'completed', 'failure'), run(1, '2026-12-24T21:00:00Z', 1, 'completed', 'success')];
  ghApi = url => url.includes('/radar.yml/runs') ? { workflow_runs: radar } : url.includes('/workflows/') ? { workflow_runs: [run(9, '2026-12-25T05:00:00Z', 1, 'completed', 'success')] }
    : url.includes('/jobs') ? { jobs: [{ name: 'films', conclusion: 'failure', steps: [{ name: 'Set up job', conclusion: 'success' }, { name: 'Run bash tools/ci/deps.sh fonts-inter ffmpeg', conclusion: 'failure' }] }] } : null;
  calls.length = 0; assert.equal(await W.buildWatch(env, now), 'ok');   // try 2 failed 20 min ago: its retry is still due — no alarm
  radar = [run(4, '2026-12-25T05:59:00Z', 4, 'completed', 'failure'), ...radar];
  calls.length = 0; assert.equal(await W.buildWatch(env, now), 'radar.yml FINAL FAILURE');
  const m = calls.find(c => c.m === 'sendMessage' && c.body.chat_id === '111'); assert.ok(m && /после 4 попыток/.test(m.body.text) && /deps\.sh/.test(m.body.text) && /runs\/4/.test(m.body.text) && /Последнее успешное обновление/.test(m.body.text), m && m.body.text);
  calls.length = 0; await W.buildWatch(env, now + 600e3); assert.ok(!calls.some(c => c.m === 'sendMessage'));   // once
  const S = JSON.parse((await env.DB.prepare("SELECT v FROM meta WHERE k = 'build_status'").first()).v); assert.equal(S['radar.yml'].attempt, 4); assert.equal(S['radar.yml'].last_ok, '2026-12-24T21:00:00Z');
  radar = [run(5, '2026-12-25T06:30:00Z', 1, 'completed', 'failure')];   // a failure whose retry never came (45 min later)
  calls.length = 0; assert.equal(await W.buildWatch(env, Date.parse('2026-12-25T07:15:00Z')), 'radar.yml FINAL FAILURE');
  assert.equal(W.nextBuild([[8, 50], [20, 50]], Date.parse('2026-12-25T09:00:00Z')), '2026-12-25T20:50:00.000Z');
  ghApi = null;
});

test('«Данные обновились»: one message to the admin when a set is replaced; all fresh → the green line; the first look only remembers', async () => {
  const W = await import('../worker.js?fresh'); const now = Date.parse('2026-12-25T04:00:00Z');
  await env.DB.prepare("INSERT OR REPLACE INTO meta (k, v) VALUES ('admin', '111')").run();
  meta = { run: '2026-12-24T12:00Z', made: '2026-12-25T03:00Z', films: [1, 2, 3] };   // every material answers with this record in the test
  calls.length = 0; assert.equal(await W.freshWatch(env, now), 'first look'); assert.ok(!calls.some(c => c.m === 'sendMessage'));
  assert.equal(await W.freshWatch(env, now + 600e3), 'no change');
  meta = { ...meta, made: '2026-12-25T03:51Z' }; calls.length = 0; assert.equal(await W.freshWatch(env, now + 1200e3), 'told: 7');
  const m = calls.find(c => c.m === 'sendMessage'); assert.ok(/Данные обновились/.test(m.body.text) && /На всех фото и видео сформированы свежие данные/.test(m.body.text), m.body.text);
  meta = { ...meta, made: '2026-12-25T04:30Z' }; calls.length = 0; await W.freshWatch(env, Date.parse('2026-12-26T12:00:00Z'));
  assert.ok(/Не все материалы свежие/.test(calls.find(c => c.m === 'sendMessage').body.text));
});

test('today\'s channel films updated in place: a post without the full text gets the new checked film and its text once, same post, same buttons', async () => {
  const W = await import('../worker.js?refresh'); const now = Date.parse('2026-12-29T06:00:00Z'), day = '2026-12-29';
  const put = (k, v) => env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(k, v).run();
  await put(`film_post_${day}_uz_cloud`, '2026-12-29T04:00:00.000Z'); await put(`msg_film_${day}_uz_cloud`, '[321]');   // posted by the old version: no record of its text
  const films = ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h', caption: `☁️ <b>Matn ${k}</b>\nhisob 00 UTC`, text_problems: [] }));
  meta = { run: '2026-12-28T12:00Z', res: '0p1', made: '2026-12-29T05:40Z', films }; calls.length = 0;
  assert.equal(await W.refreshFilms(env, now), 'uz_cloud: updated');
  const e = calls.find(c => c.m === 'editMessageMedia'); assert.equal(e.body.message_id, 321); assert.equal(e.body.media.type, 'video');
  assert.ok(e.body.media.media.includes('cloud_72h_uz.mp4') && e.body.media.caption.startsWith('☁️ <b>Matn cloud</b>')); assert.equal(e.body.reply_markup.inline_keyboard[0].length, 2);
  calls.length = 0; assert.equal(await W.refreshFilms(env, now + 600e3), 'nothing'); assert.ok(!calls.some(c => c.m === 'editMessageMedia'));   // once
  assert.ok(!calls.some(c => /delete/i.test(c.m)));
});

test('a post made today by the previous version (ids cloud/temp/precip) is never sent again', async () => {
  const W = await import('../worker.js?legacy'); const day = '2026-12-30', at = hm => Date.parse(`${day}T${hm}:00Z`) - 5 * 3600e3;
  for (const id of ['cloud', 'temp', 'precip']) await env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(`film_post_${day}_${id}`, '2026-12-30T04:00:00.000Z').run();
  meta = { run: '2026-12-29T12:00Z', res: '0p1', made: '2026-12-30T03:00Z', films: ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h', caption: 'x', text_problems: [] })) };
  have = new Set(['cloud', 'temp', 'precip'].map(l => FILES.film(l, '72h'))); calls.length = 0;
  for (const hm of ['10:30', '10:40', '10:50']) await W.postFilms(env, at(hm));
  assert.ok(!calls.some(c => c.m === 'sendVideo'));
});

test('audit 25.12: the previous version\'s posts are updated in place too; a set without any text is never posted with a bare caption', async () => {
  const W = await import('../worker.js?audit'); const day = '2026-12-31', at = hm => Date.parse(`${day}T${hm}:00Z`) - 5 * 3600e3;
  const put = (k, v) => env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(k, v).run();
  await put(`film_post_${day}_precip`, '2026-12-31T05:20:00.000Z'); await put(`msg_film_${day}_precip`, '[777]');
  const films = ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h', caption: `🌧 <b>Matn ${k}</b>`, text_problems: [] }));
  meta = { run: '2026-12-30T12:00Z', res: '0p1', made: '2026-12-31T05:50Z', films }; calls.length = 0;
  assert.equal(await W.refreshFilms(env, at('11:00')), 'uz_precip: updated'); assert.equal(calls.find(c => c.m === 'editMessageMedia').body.message_id, 777);
  // a set built by the old version (no caption, no summary): no post with a bare caption — it waits, then a technical note
  const day2 = '2027-01-01', at2 = hm => Date.parse(`${day2}T${hm}:00Z`) - 5 * 3600e3;
  meta = { run: '2026-12-31T12:00Z', res: '0p1', made: '2027-01-01T03:00Z', films: ['cloud', 'temp', 'precip'].map(k => ({ kind: k, per: '72h' })) }; calls.length = 0;
  assert.match(await W.postFilms(env, at2('09:00')), /waiting/); assert.ok(!calls.some(c => c.m === 'sendVideo'));
  assert.equal(await W.postFilms(env, at2('13:01')), 'uz_cloud: technical note'); assert.ok(!calls.some(c => c.m === 'sendVideo'));
});

test('the run is not shown under posts (admin panel only): a caption built before is cleaned', async () => {
  const { noRun } = await import('../worker.js');
  assert.equal(noRun('🌧 <b>X</b>\n<i>ECMWF IFS 0,1° · hisob 24-dekabr 12 UTC</i>\n…\n<i>ECMWF IFS 0,1° · прогон 24 декабря 12 UTC</i>'), '🌧 <b>X</b>\n<i>ECMWF IFS 0,1°</i>\n…\n<i>ECMWF IFS 0,1°</i>');
});

test('«Погода на ночь»: a post made outside the window (12:20) does not block the evening one; one made inside does', async () => {
  const W = await import('../worker.js');
  assert.equal(W.inWindow(true, Date.parse('2026-12-25T07:20:00Z')), false);   // 12:20 Tashkent
  assert.equal(W.inWindow(true, Date.parse('2026-12-25T12:00:00Z')), true);    // 17:00 Tashkent
});
test('«posted» from a GitHub run at 12:10 (outside the night window) does not stop the evening night post', () => {
  const src = fs.readFileSync(new URL('../worker.js', import.meta.url), 'utf8');
  assert.ok(src.includes("if (M.posted && M.posted_at && !inWindow(!!M.night, Date.parse(M.posted_at))) M.posted = false;"));
});
