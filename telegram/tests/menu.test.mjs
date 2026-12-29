// The menu of 22.12.2026: Uzbek and Russian × 4 territories × (3 layers × 3 periods + 2 weekly maps); today's weather; the channel album.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { d1, member5 } from './d1.mjs';
import W, { ULAYERS, filmCaption, addLink, dispatch, JOBS, due, inWindow, postWeek, weekUrls, capOne, tgLen, CAP, briefShort, briefWeek, menu, onCallback, calWeek, postShort, capBoth, T, LANGS, TERR, LAYERS, PERIODS, WLAYERS, FILES, CHAN } from '../worker.js';

const calls = []; let vjson = null, have = new Set(), wjson = null, json = null, stored = null, kvs = {}, fileId = null;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (o.method === 'HEAD') return { ok: have.has(url) };
  if (url.includes('short.json')) return { ok: !!json, json: async () => json };
  if (url.includes('week.json')) return { ok: !!wjson, json: async () => wjson };
  if (url.includes('video.json')) return { ok: !!vjson, json: async () => vjson };
  const m = url.split('/').pop(), body = JSON.parse(o.body || '{}'); calls.push({ m, body });
  return { json: async () => ({ ok: true, result: { message_id: 7, ...(fileId && m === 'sendVideo' ? { video: { file_id: fileId } } : {}) } }) };
};
const { db, D1 } = d1(member5()); const env = { BOT_TOKEN: 'x', DB: D1 };
const cb = (data, extra = {}) => ({ id: '1', data, from: { language_code: 'ru' }, message: { chat: { id: 5 }, message_id: 9, ...extra } });
const last = () => calls[calls.length - 1];
const allData = kb => kb.flat().map(x => x.callback_data);
const C = { uz: { head: '☀️ Bugun kunduzi · 22-dekabr', text: 'Toshkentda −2°.' }, ru: { head: '☀️ Сегодня днём · 22 декабря', text: 'В Ташкенте −2°.' } };

test('only Uzbek and Russian', () => { assert.deepEqual(LANGS, ['uz', 'ru']); assert.equal(T.en, undefined); assert.ok(!JSON.stringify(menu('ru', 'lang').kb).includes('English')); });

test('main menu (23.12.2026; + Eurasia 29.12.2026): Uzbekistan | Districts, World | Mountains, Europe | Asia, Eurasia (full width), My places | Notifications, Settings | About', () => {
  for (const L of LANGS) { const m = menu(L, 'main'); assert.deepEqual(m.kb.map(r => r.length), [2, 2, 2, 1, 2, 2]);
    assert.deepEqual(allData(m.kb), [`t:${L}:uz`, `D:${L}`, `t:${L}:world`, `m:${L}`, `t:${L}:europe`, `t:${L}:asia`, `t:${L}:eurasia`, `F:${L}`, `N:${L}`, `S:${L}`, `I:${L}`]);
    assert.deepEqual(menu(L, 'main', null, null, { admin: true }).kb.at(-1).map(x => x.callback_data), ['A:home']); }
});

test('Uzbekistan: «today\'s weather» first, the full width; not in the other territories', () => {
  assert.deepEqual(menu('uz', 'terr', 'uz').kb[0].map(x => x.text), ['🌤 Bugungi ob-havo']); assert.deepEqual(menu('ru', 'terr', 'uz').kb[0].map(x => x.text), ['🌤 Погода сегодня']);
  for (const L of ['uz', 'ru']) assert.ok(!menu(L, 'terr', 'uz').kb.flat().some(x => String(x.callback_data).startsWith('Tn:')), 'no current-temperature button (the owner, 25.12)');
  for (const t of ['world', 'europe', 'asia', 'eurasia']) assert.deepEqual(menu('ru', 'terr', t).kb.map(r => r.length), [2, 2, 1, 2]);   // + the wind film (29.12.2026)
});

test('every territory → layer → period → its video or the note; Back one level up', async () => {
  for (const L of LANGS) for (const terr of TERR) for (const layer of LAYERS) {
    const lm = menu(L, 'layer', terr, layer); assert.deepEqual(lm.kb.map(r => r.length), [1, 2, 2]); assert.equal(lm.kb[2][0].callback_data, `t:${L}:${terr}`);
    for (const per of PERIODS) {
      const url = terr === 'uz' && ULAYERS.includes(layer) ? FILES.film(layer, per) : FILES.video(terr, layer, per, L); have = new Set([url]); calls.length = 0; await onCallback(env, cb(`v:${L}:${terr}:${layer}:${per}`));
      const v = calls.find(c => c.m === 'sendVideo'); assert.ok(v && v.body.video.startsWith(url)); assert.deepEqual(allData(v.body.reply_markup.inline_keyboard), [`l:${L}:${terr}:${layer}`, `h:${L}`]);
      have = new Set(); calls.length = 0; await onCallback(env, cb(`v:${L}:${terr}:${layer}:${per}`)); assert.equal(last().body.text, T[L].none);
    }
  }
});

test('weekly maps: the calendar week Monday–Sunday', async () => {
  assert.equal(calWeek(new Date('2026-12-22T10:00:00Z')).label, '28.12.2026–03.01.2027');
  assert.equal(calWeek(new Date('2026-12-27T20:00:00Z')).label, '04.01.2027–10.01.2027');
  for (const L of LANGS) for (const terr of TERR) for (const layer of WLAYERS) {
    const url = FILES.week(terr, layer, calWeek().monday, L); have = new Set([url]); calls.length = 0; await onCallback(env, cb(`p:${L}:${terr}:${layer}`));
    const ph = calls.find(c => c.m === 'sendPhoto'); assert.ok(ph && ph.body.photo.startsWith(url) && ph.body.caption.includes(calWeek().label));
  }
});

test('today\'s weather: the built film with its comment as a quote', async () => {
  json = { ok: true, key: '2026-12-22_day', made: new Date().toISOString(), files: { uz: 'short_uz.mp4', ru: 'short_ru.mp4' }, comment: C };
  for (const L of LANGS) { have = new Set([FILES.short(L)]); calls.length = 0; await onCallback(env, cb(`n:${L}`));
    const v = calls.find(c => c.m === 'sendVideo'); assert.ok(v.body.video.startsWith(FILES.short(L))); assert.ok(v.body.caption.includes('<blockquote>') && v.body.caption.includes(C[L].text)); }
});

test('English stored → the language screen', async () => {
  db.exec("INSERT OR REPLACE INTO osmon_lang VALUES (5, 'en')"); calls.length = 0; await onCallback(env, cb('h:'));
  assert.ok(calls.some(c => c.m === 'editMessageText' && /Tilni tanlang/.test(c.body.text))); db.exec('DELETE FROM osmon_lang WHERE chat_id = 5');
});

test('the channel: one album (uz first, ru second, the comment in both), once per period; a copy to the owner; no double when GitHub posted', async () => {
  db.exec("INSERT OR REPLACE INTO meta VALUES ('admin', '42')"); have = new Set([FILES.short('uz'), FILES.short('ru')]); json = { ...json, ok: true, posted: false, night: true, key: '2026-12-22_night', made: new Date().toISOString() };
  const eve = Date.UTC(2026, 11, 22, 12, 20), dawn = Date.UTC(2026, 11, 22, 19, 15);   // 17:20 and 00:15 Tashkent
  json.made = new Date(dawn - 60e3).toISOString(); calls.length = 0; assert.equal(await postShort(env, dawn), 'outside window'); assert.equal(calls.length, 0);
  json.made = new Date(eve - 60e3).toISOString(); calls.length = 0; assert.equal(await postShort(env, eve), 'posted');
  const g = calls.filter(c => c.m === 'sendMediaGroup'); assert.equal(g.length, 2); assert.equal(g[0].body.chat_id, CHAN); assert.equal(g[1].body.chat_id, '42');
  assert.ok(g[0].body.media[0].media.includes('short_uz') && g[0].body.media[1].media.includes('short_ru')); assert.equal(g[0].body.media[0].caption, addLink(capBoth(C), 'today'));
  assert.ok(capBoth(C).indexOf(C.uz.text) < capBoth(C).indexOf(C.ru.text)); assert.ok(capBoth(C).endsWith('📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'));
  calls.length = 0; await postShort(env, eve); assert.equal(calls.filter(c => c.m === 'sendMediaGroup').length, 0);   // once
  json = { ...json, key: '2026-12-23_day', posted: true }; calls.length = 0; await postShort(env, eve);
  assert.deepEqual(calls.filter(c => c.m === 'sendMediaGroup').map(c => c.body.chat_id), ['42']);   // GitHub posted: only the owner's copy
  json = { ...json, key: 'x', posted: false, files: { uz: 'short_uz.mp4' } }; calls.length = 0; assert.equal(await postShort(env, eve), 'not ready'); assert.equal(calls.length, 0);
});

test('speed: the tap is answered in the webhook reply; a sent film is resent by its Telegram file_id, without a download', async () => {
  calls.length = 0; let waited = null;
  const res = await W.fetch({ method: 'POST', json: async () => ({ callback_query: cb('t:ru:uz') }) }, env, { waitUntil: p => { waited = p; } });
  assert.deepEqual(await res.json(), { method: 'answerCallbackQuery', callback_query_id: '1' }); await waited;
  assert.ok(!calls.some(c => c.m === 'answerCallbackQuery')); assert.ok(calls.some(c => c.m === 'editMessageText'));
  const url = FILES.film('temp', '72h'); have = new Set([url]); fileId = 'FID1'; calls.length = 0;
  await onCallback(env, cb('v:ru:uz:temp:72h')); assert.ok(calls.find(c => c.m === 'sendVideo').body.video.startsWith(url));
  have = new Set(); calls.length = 0; await onCallback(env, cb('v:ru:uz:temp:72h'));
  assert.equal(calls.find(c => c.m === 'sendVideo').body.video, 'FID1'); fileId = null;
});

test('the owner\'s update briefing: what data, which run, when built, where it went', () => {
  const t = briefShort({ made: '2026-12-22T12:12Z', run: '2026-12-22T00:00Z', night: true, date: '2026-12-22', files: { uz: 1, ru: 1 } }, '✓ опубликовано');
  assert.ok(t.includes('22.12 17:12') && t.includes('прогон 22.12 00:00 UTC') && t.includes('ночь') && t.includes('uz ✓ · ru ✓') && t.includes('✓ опубликовано'));
  const w = briefWeek({ made: '2026-12-22T13:42Z', run: '2026-12-22T00Z', week: ['2026-12-21', '2026-12-27'], complete: true });
  assert.ok(w.includes('22.12 18:42') && w.includes('прогон 22.12 00:00 UTC') && w.includes('данные полные'));
});

test('under every post: the information block as a quote, inside the caption (≤ 1024), the comment shortened if needed', () => {
  const long = { uz: { head: '🌙 Bugun tunda · 22-dekabrdan 23-dekabrga o‘tar kechasi, 18:00–09:00', text: 'Viloyatlarda harorat −17°…+3°. Toshkentda tunda −9° gacha, kechqurun −5°. Yog‘ingarchilik kutilmaydi. Eng sovuq — Qoraqalpog‘istonda (−17°), eng iliq — Surxondaryoda (+3°). Kechagiga nisbatan o‘rtacha 4° sovuqroq.' },
    ru: { head: '🌙 Сегодня ночью · ночь с 22 на 23 декабря, 18:00–09:00', text: 'По областям −17°…+3°. В Ташкенте ночью до −9°, вечером −5°. Без осадков. Холоднее всего в Каракалпакстане (−17°), теплее всего в Сурхандарье (+3°). По сравнению со вчера в среднем на 4° холоднее.' } };
  const c = capBoth(long); assert.ok(tgLen(c) <= CAP, tgLen(c)); assert.ok(c.includes('<blockquote expandable>') && c.includes('независимый информационный проект') && c.includes('mustaqil axborot loyihasi') && c.includes('обращайтесь в Узгидромет') && c.includes('O‘zgidrometga murojaat'));
  assert.ok(c.includes('По областям −17°…+3°.') && c.includes('Viloyatlarda harorat −17°…+3°.'));
  for (const L of LANGS) { const o = capOne(long[L], L); assert.ok(tgLen(o) <= CAP && o.includes(L === 'ru' ? 'независимый информационный проект' : 'mustaqil axborot loyihasi')); }
});

test('the weekly forecast: in the bot an album of 3 maps in the user\'s language; in the channel the 3 Uzbek maps once a week, only when publish', async () => {
  assert.deepEqual(menu('ru', 'terr', 'uz').kb[1].map(x => x.text), ['📅 Прогноз на неделю']); assert.deepEqual(menu('uz', 'terr', 'uz').kb[1].map(x => x.text), ['📅 Haftalik prognoz']);
  wjson = { monday: '2026-12-21', made: '2026-12-22T15:00Z', complete: true, publish: false, caption: '<b>c</b>', caption_one: { uz: 'cu', ru: 'cr' } };
  for (const L of LANGS) { have = new Set(weekUrls(wjson, L)); calls.length = 0; await onCallback(env, cb(`k:${L}`));
    const g = calls.find(c => c.m === 'sendMediaGroup'); assert.equal(g.body.media.length, 3); assert.equal(g.body.media[0].caption, L === 'uz' ? 'cu' : 'cr');
    assert.ok(g.body.media.every((m, i) => m.media.startsWith(weekUrls(wjson, L)[i]))); }
  have = new Set([...weekUrls(wjson, 'uz'), ...weekUrls(wjson, 'ru')]); calls.length = 0;
  assert.equal(await postWeek(env), 'not to post'); wjson.publish = true;
  assert.equal(await postWeek(env), 'posted'); const g = calls.find(c => c.m === 'sendMediaGroup'); assert.equal(g.body.chat_id, CHAN); assert.equal(g.body.media.length, 3);
  assert.ok(g.body.media.every(m => m.media.includes('_uz.png')) && g.body.media[0].caption === addLink('<b>c</b>', 'week'));
  assert.equal(await postWeek(env), 'already'); wjson = null;
});

test('windows: the day film 05–13, the night film 16–24 (Tashkent)', () => {
  const at = h => Date.UTC(2026, 11, 23, (h + 19) % 24, 0);   // h o'clock in Tashkent
  assert.ok(inWindow(false, at(6)) && !inWindow(false, at(0)) && !inWindow(false, at(14)));
  assert.ok(inWindow(true, at(17)) && inWindow(true, at(23)) && !inWindow(true, at(0)) && !inWindow(true, at(9)));
});

test('on time: the bot starts the builds at 05:40, 16:40 and 09:00 Tashkent, once a day, Saturday\'s weekly is published', async () => {
  const at = (d, h, m) => Date.UTC(2026, 11, d, h - 5, m);   // Tashkent → UTC
  assert.equal(due(JOBS[0], at(23, 5, 50)), '2026-12-23'); assert.equal(due(JOBS[0], at(23, 6, 45)), null); assert.equal(due(JOBS[1], at(23, 16, 40)), '2026-12-23');
  db.exec("DELETE FROM meta WHERE k LIKE 'disp_%'"); const real = globalThis.fetch, sent = [];
  globalThis.fetch = async (url, o) => { if (String(url).includes('api.github.com')) { sent.push({ url, body: JSON.parse(o.body) }); return { ok: true, status: 204 }; } return real(url, o); };
  assert.equal(await dispatch({ ...env }, at(23, 5, 50)), 'no token');
  const e2 = { ...env, GH_DISPATCH: 't' };
  await dispatch(e2, at(23, 5, 50)); await dispatch(e2, at(23, 6, 0));
  assert.equal(sent.length, 1); assert.ok(sent[0].url.endsWith('/short.yml/dispatches')); assert.deepEqual(sent[0].body.inputs, { when: 'day' });
  await dispatch(e2, at(26, 9, 5)); assert.deepEqual(sent.at(-1).body.inputs, { week: 'auto', publish: 'true' });   // Saturday
  await dispatch(e2, at(24, 9, 5)); assert.deepEqual(sent.at(-1).body.inputs, { week: 'auto', publish: 'false' });
  globalThis.fetch = real;
});
