// Every combination of the new menu (22.12.2026): 3 languages × 4 territories × (3 layers × 3 periods + 2 weekly maps), «Back» and «Main menu» everywhere.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import W, { menu, onCallback, calWeek, T, LANGS, TERR, LAYERS, PERIODS, WLAYERS, FILES } from '../worker.js';

const calls = []; let have = new Set();
globalThis.fetch = async (url, o = {}) => {
  if (o.method === 'HEAD') return { ok: have.has(String(url)) };
  const m = String(url).split('/').pop(), body = JSON.parse(o.body || '{}'); calls.push({ m, body });
  return { json: async () => ({ ok: true, result: { message_id: 7 } }) };
};
const env = { BOT_TOKEN: 'x', DB: { prepare: () => ({ run: async () => ({}), bind: () => ({ first: async () => null, run: async () => ({}) }) }) } };
const cb = (data, extra = {}) => ({ id: '1', data, from: { language_code: 'ru' }, message: { chat: { id: 5 }, message_id: 9, ...extra } });
const last = () => calls[calls.length - 1];
const allData = kb => kb.flat().map(x => x.callback_data);

test('main menu: Uzbekistan alone, the world alone, Europe | Asia together; three languages', () => {
  for (const L of LANGS) {
    const m = menu(L, 'main');
    assert.equal(m.kb[0].length, 1); assert.equal(m.kb[1].length, 1); assert.equal(m.kb[2].length, 2);
    assert.deepEqual(allData(m.kb.slice(0, 3)), [`t:${L}:uz`, `t:${L}:world`, `t:${L}:europe`, `t:${L}:asia`]);
  }
});

test('every territory → layer → period sends its own video, or the note in its language; Back goes one level up', async () => {
  for (const L of LANGS) for (const terr of TERR) {
    const tm = menu(L, 'terr', terr); assert.deepEqual(tm.kb.map(r => r.length), [2, 2, 2]); assert.deepEqual(allData(tm.kb.slice(2)), [`h:${L}`, `h:${L}`]);
    for (const layer of LAYERS) {
      const lm = menu(L, 'layer', terr, layer); assert.deepEqual(lm.kb.map(r => r.length), [1, 2, 2]); assert.equal(lm.kb[2][0].callback_data, `t:${L}:${terr}`);
      for (const per of PERIODS) {
        const url = FILES.video(terr, layer, per, L);
        have = new Set([url]); calls.length = 0; await onCallback(env, cb(`v:${L}:${terr}:${layer}:${per}`));
        const v = calls.find(c => c.m === 'sendVideo'); assert.ok(v, `${L} ${terr} ${layer} ${per}: no video`); assert.ok(v.body.video.startsWith(url));
        assert.deepEqual(allData(v.body.reply_markup.inline_keyboard), [`l:${L}:${terr}:${layer}`, `h:${L}`]);
        have = new Set(); calls.length = 0; await onCallback(env, cb(`v:${L}:${terr}:${layer}:${per}`));
        assert.equal(last().m, 'sendMessage'); assert.equal(last().body.text, T[L].none);
      }
    }
  }
});

test('weekly maps: the calendar week Monday–Sunday, a picture per territory and layer', async () => {
  const w = calWeek(new Date('2026-12-22T10:00:00Z')); assert.equal(w.label, '28.12.2026–03.01.2027'); assert.equal(w.monday, '2026-12-28');
  assert.equal(calWeek(new Date('2026-12-27T18:00:00Z')).label, '28.12.2026–03.01.2027');   // Sunday evening in Tashkent: still the next Monday
  assert.equal(calWeek(new Date('2026-12-27T20:00:00Z')).label, '04.01.2027–10.01.2027');   // Monday 01:00 in Tashkent: the week after
  for (const L of LANGS) for (const terr of TERR) {
    const wm = menu(L, 'week', terr); assert.deepEqual(wm.kb.map(r => r.length), [2, 2]); assert.equal(wm.kb[1][0].callback_data, `t:${L}:${terr}`);
    for (const layer of WLAYERS) {
      const url = FILES.week(terr, layer, calWeek().monday, L); have = new Set([url]); calls.length = 0; await onCallback(env, cb(`p:${L}:${terr}:${layer}`));
      const ph = calls.find(c => c.m === 'sendPhoto'); assert.ok(ph); assert.ok(ph.body.photo.startsWith(url)); assert.ok(ph.body.caption.includes(calWeek().label));
      assert.deepEqual(allData(ph.body.reply_markup.inline_keyboard), [`w:${L}:${terr}`, `h:${L}`]);
    }
  }
});

test('from under a video «Back» opens the menu as a new message; from a menu it edits in place', async () => {
  calls.length = 0; await onCallback(env, cb('l:ru:asia:wind', { video: {} })); assert.ok(calls.some(c => c.m === 'sendMessage' && /Азия/.test(c.body.text)));
  calls.length = 0; await onCallback(env, cb('l:ru:asia:wind')); assert.ok(calls.some(c => c.m === 'editMessageText'));
});

test('language switch and /start', async () => {
  calls.length = 0; await onCallback(env, cb('L:en')); assert.ok(calls.some(c => c.m === 'editMessageText' && /Choose a territory/.test(c.body.text)));
  calls.length = 0; await W.fetch({ method: 'POST', json: async () => ({ message: { chat: { id: 5, type: 'private' }, from: { language_code: 'uz' }, text: '/start' } }) }, env);
  assert.ok(calls.some(c => c.m === 'sendMessage' && /Hududni tanlang/.test(c.body.text || '')));
});
