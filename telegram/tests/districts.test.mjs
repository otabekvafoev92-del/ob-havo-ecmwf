// «Погода по районам» in the bot (23.12.2026): region → place → card → every button, both languages; my places; search; /today, /tomorrow; the daily forecast.
// The data are a real IFS 0.1° build of three places (tests/fixtures, run 23.12 00 UTC).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { d1, member5 } from './d1.mjs';
import { onCallback, onMessage, dailyTick, drain, cardText, tomorrowText, LANGS } from '../worker.js';

const FX = p => JSON.parse(fs.readFileSync(new URL(`./fixtures/${p}`, import.meta.url)));
let calls = [], dataOk = true;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (o.method === 'HEAD') return { ok: true, headers: { get: () => null } };
  if (url.includes('/dfc/index.json')) return { ok: dataOk, json: async () => FX('index.json') };
  if (url.includes('/dfc/r1.json')) return { ok: dataOk, json: async () => FX('r1.json') };
  if (url.includes('raw.githubusercontent.com')) return { ok: false, json: async () => null };
  const m = url.split('/').pop(), body = typeof o.body === 'string' ? JSON.parse(o.body) : {}; calls.push({ m, body });
  if (m === 'sendMediaGroup') return { json: async () => ({ ok: true, result: [{ message_id: 7, photo: [{ file_id: 'A' }] }, { message_id: 8, photo: [{ file_id: 'B' }] }] }) };
  if (m === 'sendPhoto') return { json: async () => ({ ok: true, result: { message_id: 9, photo: [{ file_id: 'P' }] } }) };
  return { json: async () => ({ ok: true, result: { message_id: 1 } }) };
};
const env = () => { const { db, D1 } = d1(member5() + "INSERT INTO osmon_lang VALUES (5, 'ru');"); calls = []; dataOk = true; return { db, env: { BOT_TOKEN: 'x', DB: D1 } }; };
const cb = (data, extra = {}) => ({ id: 'q', data, from: { id: 5, first_name: 'A' }, message: { chat: { id: 5 }, message_id: 3, ...extra } });
const msg = t => ({ chat: { id: 5, type: 'private' }, from: { id: 5, first_name: 'A' }, text: t, message_id: 2 });
const txt = () => calls.filter(c => c.body.text || c.body.caption).map(c => c.body.text || c.body.caption).join('\n');
const kbs = () => calls.flatMap(c => ((c.body.reply_markup || {}).inline_keyboard || []).flat().map(x => x.callback_data).filter(Boolean));
const bad = s => /undefined|NaN|null|\[object/.test(s);

test('the path: main menu → districts → region → place → card with the approved button panel (both languages)', async () => {
  const { env: E } = env();
  for (const L of LANGS) {
    calls = []; await onCallback(E, cb(`D:${L}`)); assert.ok(kbs().includes(`Dr:${L}:r1`), 'regions'); assert.ok(!/готовится|tayyorlanmoqda/i.test(txt()));
    calls = []; await onCallback(E, cb(`Dr:${L}:r1`)); assert.ok(kbs().includes(`Dp:${L}:r1-city_andijon`), 'places');
    calls = []; await onCallback(E, cb(`Dp:${L}:r1-city_andijon`)); const t = txt(), kb = calls.at(-1).body.reply_markup.inline_keyboard;
    assert.ok(!bad(t), t); assert.match(t, L === 'ru' ? /Андижан[\s\S]*ощущается[\s\S]*Ветер[\s\S]*порывы[\s\S]*Влажность[\s\S]*Давление на уровне моря[\s\S]*Облачность[\s\S]*Осадки за сегодня[\s\S]*Снежный покров/ : /Andijon[\s\S]*his qilinadi[\s\S]*Shamol/);
    assert.ok(!/ECMWF|Узгидромет|O‘zgidromet/.test(t), 'the model line and the note: not for users');
    assert.deepEqual(kb.map(r => r.length), [3, 2, 2, 2, 2, 2]);
    assert.deepEqual(kb.slice(0, 4).flat().map(x => x.callback_data.split(':').pop()), ['h72', 'd7', 'd14', 'mg', 'pr', 'wd', 'fg', 'sn', 's48']);
    assert.deepEqual(kb[5].map(x => x.callback_data), [`Dr:${L}:r1`, `h:${L}`]);
  }
});

test('every button of the card answers, with real values and the right media', async () => {
  const { env: E } = env();
  for (const L of LANGS) for (const k of ['h72', 'd7', 'd14', 'mg', 'pr', 'wd', 'fg', 'sn', 's48']) {
    calls = []; await onCallback(E, cb(`Dk:${L}:r1-city_andijon:${k}`)); const t = txt();
    assert.ok(calls.length && !bad(t), `${L} ${k}: ${t.slice(0, 300)}`);
    if (['h72', 'd7', 'mg'].includes(k)) assert.ok(calls.some(c => c.m === 'sendPhoto' && c.body.photo.includes(`r1-city_andijon_${k}_${L}.jpg`)), k);
    if (k === 'd14') { const g = calls.find(c => c.m === 'sendMediaGroup'); assert.ok(g.body.media[0].media.includes('_d7_') && g.body.media[1].media.includes('_w2_')); assert.ok(!g.body.media[0].caption); }
    if (['h72', 'd7', 'mg', 'd14'].includes(k)) { assert.ok(!calls.some(c => c.m === 'sendPhoto' && c.body.caption), 'no caption under the picture'); assert.ok(!calls.some(c => c.m === 'sendMessage' && /ECMWF|прогон|hisob/.test(c.body.text)), 'no technical message'); }
  }
});

test('my places: save, main place, remove; /today and /tomorrow use the main place; search by name', async () => {
  const { db, env: E } = env();
  await onCallback(E, cb('Ds:ru:r1-city_andijon')); await onCallback(E, cb('Ds:ru:r1-city_toshkent'));
  assert.deepEqual(db.prepare('SELECT pid, main FROM favs ORDER BY added').all().map(r => [r.pid, r.main]), [['r1-city_andijon', 1], ['r1-city_toshkent', 0]]);
  calls = []; await onCallback(E, cb('F:ru')); assert.ok(kbs().includes('Fm:ru:r1-city_toshkent')); assert.ok(!bad(txt()));
  await onCallback(E, cb('Fm:ru:r1-city_toshkent')); assert.equal(db.prepare("SELECT pid FROM favs WHERE main = 1").get().pid, 'r1-city_toshkent');
  calls = []; await onMessage(E, msg('/today')); assert.match(txt(), /Ташкент/);
  calls = []; await onMessage(E, msg('/tomorrow')); assert.match(txt(), /Погода на завтра · Ташкент/); assert.ok(!bad(txt()));
  await onCallback(E, cb('Fx:ru:r1-city_toshkent')); assert.equal(db.prepare("SELECT pid FROM favs WHERE main = 1").get().pid, 'r1-city_andijon', 'the next becomes main');
  calls = []; await onMessage(E, msg('андиж')); assert.ok(kbs().includes('Dp:ru:r1-city_andijon'), 'search ru');
  calls = []; await onMessage(E, msg('Andijon')); assert.ok(kbs().includes('Dp:ru:r1-city_andijon'), 'search uz');
  calls = []; await onMessage(E, msg('Неттакого')); assert.match(txt(), /Ничего не найдено/);
  assert.ok(db.prepare("SELECT n FROM searches WHERE q = 'андиж'").get().n >= 1, 'searches counted');
  assert.ok(db.prepare("SELECT n FROM uses WHERE k = 'district:r1-city_andijon'").get(), 'popular districts counted');
});

test('the personal daily forecast: the main place\'s card and 7 days at the chosen hour, once', async () => {
  const { db, env: E } = env();
  await onCallback(E, cb('Dd:ru:r1-city_andijon')); assert.match(txt(), /Ежедневный прогноз придёт для: <b>Андижан/);
  await onCallback(E, cb('Ndh:ru:8'));
  const at = Date.parse(new Date().toISOString().slice(0, 10) + 'T08:05:00+05:00');
  await dailyTick(E, at); await dailyTick(E, at);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM outq WHERE kind = 'daily'").get().n, 1); db.exec(`UPDATE outq SET made = '${new Date().toISOString()}'`);
  calls = []; await drain(E, 20000, 0); const p = calls.find(c => c.m === 'sendPhoto'); assert.ok(p.body.photo.includes('r1-city_andijon_d7_ru.jpg')); assert.ok(p.body.caption.length <= 1024 && /Андижан/.test(p.body.caption));
});

test('no data: a clear message, never «in preparation»', async () => {
  const { env: E } = env(); dataOk = false;
  for (const d of ['D:ru', 'Dr:uz:r1', 'Dp:ru:r1-x', 'Dk:uz:r1-x:d7']) { calls = []; await onCallback(E, cb(d)); assert.match(txt(), /недоступен|mavjud emas/, d); }
});

test('the 48-hour professional summary: one text message, the approved structure, both languages', async () => {
  const { env: E } = env();
  for (const L of LANGS) {
    calls = []; await onCallback(E, cb(`Dk:${L}:r1-city_andijon:s48`)); const c = calls.find(x => x.m === 'sendMessage'), t = c.body.text;
    assert.ok(!calls.some(x => x.m === 'sendPhoto' || x.m === 'sendVideo'), 'text only');
    assert.match(t, L === 'ru' ? /^<b>OSMON · Андижан<\/b>\n<b>Прогноз на 48 часов<\/b>\n.+\(UTC\+5\)/ : /^<b>OSMON · Andijon<\/b>\n<b>48 soatlik prognoz<\/b>/);
    assert.ok((t.match(/<code>\d\d:\d\d · +[−+]?\d+°C<\/code> \S+ [A-ZА-ЯЁa-z]/g) || []).length >= 16, '3-hourly lines: time · temperature, icon, words'); assert.match(t, /<blockquote>.+<\/blockquote>/); assert.match(t, /ECMWF IFS[^\n]*0,1°/);
    assert.match(t, /Узгидромет|O‘zgidromet/); assert.match(t, /@osmon_obhavo$/); assert.ok(!bad(t), t); assert.ok(t.length < 4096);
    const kb = c.body.reply_markup.inline_keyboard; assert.deepEqual(kb.map(r => r.map(x => x.callback_data)), [[`Dk:${L}:r1-city_andijon:d7`], [`Dp:${L}:r1-city_andijon`, `h:${L}`]]);
  }
});

test('the model line and the Uzhydromet note under the texts: for the admin only', async () => {
  const { db, env: E } = env(); db.exec("INSERT INTO meta VALUES ('admin', '5')");
  calls = []; await onCallback(E, cb('Dp:uz:r1-city_andijon')); assert.match(txt(), /ECMWF IFS modeli 0,1° · hisob[\s\S]*O‘zgidromet/);
  calls = []; await onCallback(E, cb('Dk:ru:r1-city_andijon:pr')); assert.match(txt(), /Модель ECMWF IFS 0,1°/);
});
