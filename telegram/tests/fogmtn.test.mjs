// Fog (08:00 / 20:00) and the mountains (09:00), 23.12.2026: the windows, this period's build only, film album or text, once; the bot's buttons.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { postFog, postMountains, fogSlot, mtnWindow, menu, onCallback, JOBS, FILES, CHAN } from '../worker.js';

const calls = []; let fog = null, mtn = null, kvs = {};
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (o.method === 'HEAD') return { ok: true };
  if (url.includes('fog.json')) return { ok: !!fog, json: async () => fog };
  if (url.includes('mountains.json')) return { ok: !!mtn, json: async () => mtn };
  const m = url.split('/').pop(), body = o.body && typeof o.body === 'string' ? JSON.parse(o.body) : {}; calls.push({ m, body });
  return { json: async () => ({ ok: true, result: { message_id: 7 } }) };
};
const env = { BOT_TOKEN: 'x', DB: { prepare: q => ({ run: async () => ({}), bind: (a, b) => ({
  first: async () => (q.includes('osmon_lang') ? null : (kvs[a] !== undefined ? { v: kvs[a] } : null)),
  run: async () => { if (q.includes('meta')) kvs[a] = b; return {}; } }) }) } };
const at = (d, hh, mm = 0) => Date.parse(`${d}T${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}:00+05:00`);
const reset = () => { calls.length = 0; kvs = {}; };

test('windows: fog 08–10 and 20–22, mountains 09–11 (Tashkent)', () => {
  assert.equal(fogSlot(at('2026-12-24', 7, 59)), null); assert.equal(fogSlot(at('2026-12-24', 8)), 'am'); assert.equal(fogSlot(at('2026-12-24', 10)), null);
  assert.equal(fogSlot(at('2026-12-24', 20, 30)), 'pm'); assert.equal(fogSlot(at('2026-12-24', 22)), null);
  assert.ok(!mtnWindow(at('2026-12-24', 8, 59))); assert.ok(mtnWindow(at('2026-12-24', 9))); assert.ok(!mtnWindow(at('2026-12-24', 11)));
});

test('fog: this period\'s film → one album (uz, ru) with the caption, once; an old build is never posted', async () => {
  reset(); fog = { key: '2026-12-24_am', fog: true, caption: 'C', made: '2026-12-24T02:20Z', run: '2026-12-23T18:00Z', zones: [{}] };
  assert.equal(await postFog(env, at('2026-12-24', 7, 50)), 'outside window');
  assert.equal(await postFog(env, at('2026-12-24', 8, 0)), 'posted');
  const g = calls.find(c => c.m === 'sendMediaGroup'); assert.equal(g.body.chat_id, CHAN); assert.equal(g.body.media.length, 2);
  assert.ok(g.body.media[0].media.startsWith(FILES.fog('uz'))); assert.ok(g.body.media[1].media.startsWith(FILES.fog('ru'))); assert.equal(g.body.media[0].caption, 'C');
  assert.equal(await postFog(env, at('2026-12-24', 8, 20)), 'already');
  reset(); fog = { ...fog, key: '2026-12-23_pm' }; assert.equal(await postFog(env, at('2026-12-24', 8, 10)), 'not ready'); assert.equal(calls.length, 0);
});

test('fog: no fog → a text post, no film', async () => {
  reset(); fog = { key: '2026-12-24_pm', fog: false, caption: 'Тумана нет', made: '2026-12-24T14:20Z', run: '2026-12-24T06:00Z' };
  assert.equal(await postFog(env, at('2026-12-24', 20, 0)), 'posted');
  assert.ok(!calls.some(c => c.m === 'sendMediaGroup')); assert.equal(calls.find(c => c.m === 'sendMessage').body.text, 'Тумана нет');
});

test('mountains: today\'s one film per language as one album at 09:00, once; yesterday\'s never', async () => {
  reset(); mtn = { today: '2026-12-24', caption: 'M', made: '2026-12-24T03:40Z', run: '2026-12-23T18:00Z', res: '0p1' };
  assert.equal(await postMountains(env, at('2026-12-24', 8, 50)), 'outside window');
  assert.equal(await postMountains(env, at('2026-12-24', 9, 0)), 'posted');
  const g = calls.find(c => c.m === 'sendMediaGroup'); assert.deepEqual(g.body.media.map(m => m.media.split('?')[0]), [FILES.mtn('uz'), FILES.mtn('ru')]);
  assert.equal(await postMountains(env, at('2026-12-24', 9, 30)), 'already');
  reset(); mtn = { ...mtn, today: '2026-12-23' }; assert.equal(await postMountains(env, at('2026-12-24', 9, 10)), 'not ready');
});

test('the bot: Uzbekistan menu has «fog | mountains»; each answers in the user\'s language', async () => {
  for (const L of ['uz', 'ru']) { const row = menu(L, 'terr', 'uz').kb[2].map(x => x.callback_data); assert.deepEqual(row, [`f:${L}`, `m:${L}`]); }
  reset(); fog = { fog: true, caption_one: { uz: 'U', ru: 'R' }, made: '2026-12-24T02:20Z' };
  await onCallback(env, { id: '1', data: 'f:ru', from: {}, message: { chat: { id: 5 }, message_id: 9 } });
  const v = calls.find(c => c.m === 'sendVideo'); assert.ok(v.body.video.startsWith(FILES.fog('ru'))); assert.equal(v.body.caption, 'R');
  reset(); fog = { fog: false, caption_one: { uz: 'Tuman yo‘q', ru: 'Тумана нет' } };
  await onCallback(env, { id: '1', data: 'f:uz', from: {}, message: { chat: { id: 5 }, message_id: 9 } });
  assert.ok(calls.some(c => c.m === 'sendMessage' && c.body.text === 'Tuman yo‘q'));
});

test('on time: fog builds start 06:30 and 18:30, the mountains 08:00', () => {
  const j = Object.fromEntries(JOBS.map(x => [x.id, x]));
  assert.deepEqual(j.fog_am.at, [6, 30]); assert.deepEqual(j.fog_pm.at, [18, 30]); assert.deepEqual(j.mountains.at, [8, 0]);
});
