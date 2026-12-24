// The Osmon films (24.12.2026): Uzbekistan → Temperature / Precipitation / Cloud → 72 soatlik / 7 kunlik / 14 kunlik prognoz → the film of
// the last correct ECMWF run (branch radar-live), its run in the caption; Telegram's copy (file_id) reused until a new run arrives.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { d1, member5 } from './d1.mjs';
import { menu, onCallback, FILES, ULAYERS, PERIODS, LANGS, T, filmCaption } from '../worker.js';

const calls = []; let have = new Set(), meta = null, fid = null, n = 0;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (o.method === 'HEAD') return { ok: have.has(url.split('?')[0]) };
  if (url.includes('video.json')) return { ok: !!meta, json: async () => meta };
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
    assert.ok(v.body.caption.includes(L === 'uz' ? 'hisob 24-dekabr 00 UTC' : 'прогон 24 декабря 00 UTC') && v.body.caption.includes('ECMWF IFS 0,1°'), v.body.caption);
    assert.ok(!/undefined|NaN/.test(v.body.caption));
  }
});

test('the cache: the same run → Telegram\'s copy (no download); a new run → the new file once, then its copy', async () => {
  meta = M1; const url = FILES.film('precip', '7d'); have = new Set([url]);
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); const v1 = vid().body.video, f1 = v1.startsWith('http') ? fid : v1;   // downloaded now or earlier
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); assert.equal(vid().body.video, f1);
  meta = M2; calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d'));
  assert.ok(vid().body.video.startsWith(url + '?v=2026-12-24T12:00Z')); assert.ok(vid().body.caption.includes('hisob 24-dekabr 12 UTC'));
  const f2 = fid; assert.notEqual(f2, f1);
  calls.length = 0; await onCallback(env, cb('v:uz:uz:precip:7d')); assert.equal(vid().body.video, f2);
});

test('a failed rebuild: the last correct films stay, with their own run; no film at all → the «not ready» note', async () => {
  meta = M1; have = new Set([FILES.film('cloud', '14d')]); calls.length = 0; await onCallback(env, cb('v:ru:uz:cloud:14d'));
  assert.ok(vid().body.caption.includes('прогон 24 декабря 00 UTC'));
  have = new Set(); meta = null; calls.length = 0; await onCallback(env, cb('v:ru:uz:temp:72h'));
  assert.ok(!vid()); assert.equal(calls.at(-1).body.text, T.ru.none);
});

test('captions in both languages', () => {
  assert.equal(filmCaption('uz', 'cloud', '14d', M1), '<b>🇺🇿 O‘zbekiston · Bulutlilik · 14 kunlik prognoz</b>\n<i>ECMWF IFS 0,1° · hisob 24-dekabr 00 UTC</i>\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot');
  assert.equal(filmCaption('ru', 'temp', '72h', { ...M2, res: '0p25' }), '<b>🇺🇿 Узбекистан · Температура · Прогноз на 72 часа</b>\n<i>ECMWF IFS 0,25° · прогон 24 декабря 12 UTC</i>\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot');
});

test('the schedule: after each 00 / 12 UTC run; one dataset; nothing replaced unless all 9 films pass', () => {
  const y = fs.readFileSync(new URL('../../.github/workflows/radar.yml', import.meta.url), 'utf8');
  assert.ok(y.includes("cron: '50 8,10,12 * * *'") && y.includes("cron: '50 20,22,0 * * *'"));
  assert.equal((y.match(/fetch\.py/g) || []).length, 1); assert.ok(y.includes('--langs uz') && !y.includes('--langs uz,ru'));
  assert.ok(y.indexOf('live.py validate') < y.indexOf('git push') && y.indexOf('live.py check') < y.indexOf('fetch.py'));
});

test('the channel: 09:00 cloud, 09:40 temperature, 10:20 precipitation — in order, once a day, Uzbek film, caption uz + ru', async () => {
  const { postFilms, filmSlot, filmPostCaption } = await import('../worker.js');
  const at = hm => Date.parse(`2026-12-25T${hm}:00Z`) - 5 * 3600e3;
  assert.equal(filmSlot(at('08:55')), null); assert.equal(filmSlot(at('09:05')).id, 'cloud'); assert.equal(filmSlot(at('09:45')).id, 'temp'); assert.equal(filmSlot(at('10:25')).id, 'precip'); assert.equal(filmSlot(at('11:00')), null);
  const M = { run: '2026-12-24T12:00Z', res: '0p1', made: '2026-12-24T21:30Z', films: [{ kind: 'precip', per: '72h', first: '2026-12-24T21:00Z', last: '2026-12-27T18:00Z' }] };
  const c = filmPostCaption('precip', M);
  assert.ok(c.includes('O‘zbekiston — 72 soatlik yog‘in prognozi') && c.includes('25–27-dekabr, 2026-yil') && c.includes('hisob 24-dekabr 12 UTC'));
  assert.ok(c.includes('Узбекистан — прогноз осадков на 72 часа') && c.includes('25–27 декабря 2026 г.') && c.includes('@osmon_obhavo'));
  meta = M; have = new Set([FILES.film('cloud', '72h'), FILES.film('temp', '72h'), FILES.film('precip', '72h')]);
  calls.length = 0;
  assert.equal(await postFilms(env, at('09:02')), 'posted');
  const v = calls.find(x => x.m === 'sendVideo'); assert.ok(v.body.video.includes('/radar-live/uz/cloud_72h_uz.mp4')); assert.equal(v.body.chat_id, -1005868797289);
  assert.equal(await postFilms(env, at('09:12')), 'already');
  assert.equal(await postFilms(env, at('09:41')), 'posted'); assert.equal(await postFilms(env, at('10:21')), 'posted');
  assert.equal(calls.filter(x => x.m === 'sendVideo' && x.body.chat_id === -1005868797289).length, 3);
  meta = { ...M, made: '2026-12-22T00:00Z' }; calls.length = 0;                                          // stale films are not posted
  assert.equal(await postFilms(env, Date.parse('2026-12-26T09:02:00Z') - 5 * 3600e3), 'not ready'); assert.ok(!calls.some(x => x.m === 'sendVideo'));
});
