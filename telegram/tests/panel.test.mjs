// The control panel of 23.12.2026 against a real SQLite copy of the production schema (the old bot's tables with users already in them):
// /start, the language once, the channel check (no «later», temporary errors), the main menu, every button of every screen in both languages,
// the command menus, the admin by user ID (commands and taps), confirmations, notifications (deep link, toggles, one note per post, the queue),
// the broadcast, deleting a post, the schedule, the webhook secret, the old buttons, and that nothing of the users' data is lost.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import W, { onCallback, onMessage, onMember, menu, notifMenu, setupCommands, setupWebhook, adminView, postFog, drain, dispatch, JOBS, CMDS, ADMIN_CMDS, CHAN, T, LANGS, ALLCATS, CATS, TERRS, subLink } from '../worker.js';

/* ---------- D1 on SQLite: the old production schema, with data ---------- */
function d1() {
  const db = new DatabaseSync(':memory:');
  db.exec(`CREATE TABLE users (chat_id INTEGER PRIMARY KEY, lang TEXT, mode TEXT, name TEXT, seen TEXT, region TEXT, username TEXT, place TEXT, first TEXT, sub_ok INTEGER, sub_at TEXT, sub_chk TEXT, reg TEXT, lat REAL, lon REAL, city TEXT, country TEXT, tz TEXT, loc_ok INTEGER, notif_on INTEGER, p_lat REAL, p_lon REAL, p_city TEXT, p_country TEXT, p_tz TEXT);
    CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT); CREATE TABLE osmon_lang (chat_id INTEGER PRIMARY KEY, lang TEXT);
    CREATE TABLE subs (chat_id INTEGER PRIMARY KEY, title TEXT, type TEXT, region TEXT, lang TEXT, last_run TEXT, added TEXT, post_hour INTEGER, alert_run TEXT);
    CREATE TABLE daily (day TEXT, chat_id INTEGER, PRIMARY KEY (day, chat_id)); CREATE TABLE uses (day TEXT, k TEXT, n INTEGER, PRIMARY KEY (day, k));
    CREATE TABLE searches (day TEXT, q TEXT, found INTEGER, n INTEGER, PRIMARY KEY (day, q));
    INSERT INTO meta VALUES ('admin', '111');
    INSERT INTO users (chat_id, lang, name, seen, first, sub_ok, city) VALUES (111, 'ru', 'Owner', '2026-12-20T10:00:00Z', '2026-12-01T00:00:00Z', 1, 'Tashkent'),
      (222, 'uz', 'Old uz user', '2026-12-10T10:00:00Z', NULL, NULL, 'Namangan'), (333, 'ru', 'Member', '2026-12-22T10:00:00Z', '2026-12-22T09:00:00Z', 1, NULL);
    INSERT INTO osmon_lang VALUES (333, 'ru'), (111, 'ru');
    INSERT INTO subs VALUES (-100500, 'A group', 'group', 'UZ', 'uz', '', '2026-11-01', 7, NULL);
    INSERT INTO daily VALUES ('2026-12-22', 333), ('2026-12-22', 111); INSERT INTO uses VALUES ('${new Date(Date.now() - 864e5).toISOString().slice(0, 10)}', 'f', 4); INSERT INTO searches VALUES ('${new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 10)}', 'Наманган', 1, 3);`);
  const stmt = (sql, a = []) => ({
    bind: (...x) => stmt(sql, x),
    first: async () => db.prepare(sql).get(...a) ?? null,
    all: async () => ({ results: db.prepare(sql).all(...a) }),
    run: async () => { db.prepare(sql).run(...a); return {}; },
  });
  return { db, D1: { prepare: sql => stmt(sql) } };
}

/* ---------- Telegram, GitHub, ECMWF ---------- */
let calls = [], status = {}, files = {}, nextId = 100;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  const hdr = { get: k => (k.toLowerCase() === 'last-modified' ? 'Wed, 23 Dec 2026 09:34:00 GMT' : null) };
  if (o.method === 'HEAD') return { ok: true, headers: hdr };
  if (url.includes('raw.githubusercontent.com')) { const k = Object.keys(files).find(f => url.includes(f)); return { ok: !!k, json: async () => files[k] }; }
  if (url.includes('api.github.com')) { calls.push({ m: 'github', url, body: o.body }); return { ok: true, status: 204, json: async () => [{ commit: { author: { date: '2026-12-23T09:00:00Z' }, message: 'a change' } }] }; }
  const m = url.split('/').pop(); let body = {};
  if (typeof o.body === 'string') body = JSON.parse(o.body); else if (o.body) body = { form: true };
  calls.push({ m, body });
  const R = x => ({ json: async () => x });
  if (m === 'getChatMember') { const s = status[body.user_id]; return R(s === 'ERR' ? { ok: false, error_code: 500, description: 'Internal Server Error' } : s ? { ok: true, result: { status: s } } : { ok: false, error_code: 400, description: 'Bad Request: user not found' }); }
  if (m === 'sendMediaGroup') return R({ ok: true, result: [{ message_id: 7 }, { message_id: 8 }] });
  if (m === 'sendPhoto') return R({ ok: true, result: { message_id: nextId++, photo: [{ file_id: 'P1' }] } });
  if (m === 'getWebhookInfo') return R({ ok: true, result: { url: 'https://osmon-bot.example.workers.dev/', pending_update_count: 0 } });
  if (m === 'getChatMemberCount') return R({ ok: true, result: 1234 });
  return R({ ok: true, result: { message_id: nextId++ } });
};
const fresh = () => { const { db, D1 } = d1(); calls = []; status = { 111: 'creator', 333: 'member' }; files = {}; return { db, env: { BOT_TOKEN: 'x', DB: D1, GH_DISPATCH: 't' } }; };
const msg = (id, text, first = 'Ali') => ({ chat: { id, type: 'private' }, from: { id, first_name: first, language_code: 'ru' }, text, message_id: 1 });
const cb = (id, data, extra = {}) => ({ id: 'q', data, from: { id, first_name: 'Ali', language_code: 'ru' }, message: { chat: { id }, message_id: 9, ...extra } });
const sent = m => calls.filter(c => c.m === m);
const lastText = () => { const c = [...calls].reverse().find(c => ['sendMessage', 'editMessageText', 'sendPhoto'].includes(c.m)); return c && (c.body.text || c.body.caption); };
const lastKb = () => { const c = [...calls].reverse().find(c => c.body && c.body.reply_markup && c.body.reply_markup.inline_keyboard); return c ? c.body.reply_markup.inline_keyboard : []; };
const datas = kb => kb.flat().map(x => x.callback_data).filter(Boolean);

test('new user: logo + greeting by name + language; then the channel; no «later»; the main menu after the check', async () => {
  const { db, env } = fresh();
  await onMessage(env, msg(444, '/start', 'Otabek'));
  const ph = sent('sendPhoto')[0]; assert.ok(ph, 'the welcome photo'); assert.match(ph.body.caption, /Otabek/); assert.deepEqual(datas(ph.body.reply_markup.inline_keyboard), ['L:uz', 'L:ru']);
  assert.ok(db.prepare('SELECT * FROM users WHERE chat_id = 444').get(), 'the user is saved');
  calls = []; await onCallback(env, cb(444, 'L:ru', { photo: [{}] }));
  assert.match(lastText(), /Подпишитесь на канал @osmon_obhavo/); const kb = lastKb();
  assert.equal(kb[0][0].url, 'https://t.me/osmon_obhavo'); assert.deepEqual(datas(kb), ['c:ru']); assert.ok(!JSON.stringify(kb).includes('Позже'));
  calls = []; await onCallback(env, cb(444, 'c:ru')); assert.match(lastText(), /Подписка пока не найдена/);
  status[444] = 'member'; calls = []; await onCallback(env, cb(444, 'c:ru'));
  assert.match(lastText(), /Спасибо за подписку/); assert.match(lastText(), /Ali, выберите раздел/);
  assert.deepEqual(lastKb().map(r => r.length), [2, 2, 2, 1, 2, 2], 'the main menu (+ Eurasia 29.12.2026), no admin row for a user');
  calls = []; await onMessage(env, msg(444, '/start')); assert.ok(!JSON.stringify(sent('sendPhoto')).includes('L:ru'), 'the language is never asked again'); assert.match(sent('sendPhoto')[0].body.caption, /^Здравствуйте, Ali! 👋\nДобро пожаловать в Osmon/); assert.deepEqual(sent('sendPhoto')[0].body.reply_markup.inline_keyboard.map(r => r.length), [2, 2, 2, 1, 2, 2], 'the menu under the banner');

});

test('a user of the earlier bot keeps his language (users.lang) and is not asked again', async () => {
  const { db, env } = fresh(); status[222] = 'member';
  await onMessage(env, msg(222, '/start')); assert.match(sent('sendPhoto')[0].body.caption, /^Assalomu alaykum, Ali! 👋\nOsmon — sizning shaxsiy meteorologik yordamchingiz/); assert.ok(!JSON.stringify(sent('sendPhoto')).includes('L:uz')); assert.ok(sent('sendPhoto')[0].body.reply_markup.inline_keyboard.flat().some(x => x.callback_data === 'D:uz'));
  const r = db.prepare('SELECT * FROM users WHERE chat_id = 222').get(); assert.equal(r.city, 'Namangan', 'old data kept'); assert.equal(r.lang, 'uz');
});

test('a temporary Telegram error is not an unsubscription; leaving pauses, joining resumes; settings kept', async () => {
  const { db, env } = fresh();
  await onCallback(env, cb(333, 'Nt:ru:fog')); assert.equal(db.prepare('SELECT cats FROM prefs WHERE chat_id = 333').get().cats, 'fog');
  db.exec("UPDATE users SET sub_chk = NULL"); status[333] = 'ERR'; calls = [];
  await onCallback(env, cb(333, 'h:ru')); assert.match(lastText(), /главное меню/); assert.equal(db.prepare('SELECT sub_ok FROM users WHERE chat_id = 333').get().sub_ok, 1);
  calls = []; await onMessage(env, msg(555, '/start')); await onCallback(env, cb(555, 'L:ru')); status[555] = 'ERR'; calls = [];
  await onCallback(env, cb(555, 'c:ru')); assert.match(lastText(), /не ответил/);
  await onMember(env, { chat: { id: CHAN }, new_chat_member: { status: 'left', user: { id: 333 } } });
  assert.equal(db.prepare('SELECT sub_ok FROM users WHERE chat_id = 333').get().sub_ok, 0);
  calls = []; await onCallback(env, cb(333, 'f:ru')); assert.match(lastText(), /приостановлены/);
  assert.equal(db.prepare('SELECT cats FROM prefs WHERE chat_id = 333').get().cats, 'fog', 'settings kept while paused');
  await onMember(env, { chat: { id: CHAN }, new_chat_member: { status: 'member', user: { id: 333 } } });
  calls = []; await onCallback(env, cb(333, 'h:ru')); assert.match(lastText(), /главное меню/);
});

test('every button of every user screen has a handler (both languages)', async () => {
  const { env } = fresh();
  files = { 'short.json': { ok: true, made: new Date().toISOString(), comment: { uz: { head: 'h', text: 't' }, ru: { head: 'h', text: 't' } }, files: { uz: 1, ru: 1 } },
    'week.json': { monday: '2026-12-28', made: new Date().toISOString(), caption_one: { uz: 'c', ru: 'c' } }, 'fog.json': { fog: true, made: new Date().toISOString(), caption_one: { uz: 'c', ru: 'c' } },
    'mountains.json': { made: new Date().toISOString(), caption_one: { uz: 'c', ru: 'c' } } };
  for (const L of LANGS) {
    const seen = new Set(), todo = [`h:${L}`];
    while (todo.length) {
      const d = todo.shift(); if (seen.has(d)) continue; seen.add(d);
      calls = []; await onCallback(env, cb(333, d));
      const t = JSON.stringify(calls); assert.ok(!t.includes('Меню обновилось') && !t.includes('Menyu yangilandi'), `${d} fell to the fallback`);
      assert.ok(!/undefined|NaN|\[object/.test(t), `${d}: ${t.slice(0, 300)}`);
      for (const c of calls) for (const x of datas((c.body.reply_markup || {}).inline_keyboard || [])) if (!seen.has(x) && !x.startsWith('L:') && !x.startsWith('Na:') ) todo.push(x);
    }
    assert.ok(seen.size > 60, `${L}: ${seen.size} screens visited`);
  }
});

test('nested screens always have Back and Main menu', () => {
  for (const L of LANGS) {
    const P = { cats: [], terr: [], dh: null };
    for (const m of [menu(L, 'terr', 'uz'), menu(L, 'terr', 'world'), menu(L, 'layer', 'uz', 'temp'), menu(L, 'week', 'asia'), menu(L, 'districts'), menu(L, 'favs'), menu(L, 'settings'), menu(L, 'about'), menu(L, 'help'),
      notifMenu(L, 'home', P), notifMenu(L, 'group', P, 'base'), notifMenu(L, 'group', P, 'spec'), notifMenu(L, 'group', P, 'warn'), notifMenu(L, 'terr', P), notifMenu(L, 'mine', P), notifMenu(L, 'daily', P)]) {
      const last = m.kb[m.kb.length - 1].map(x => x.text); assert.deepEqual(last, [T[L].back, T[L].home]);
    }
  }
  assert.equal(TERRS.length, 19); assert.equal(ALLCATS.length, 14); assert.deepEqual(Object.keys(CATS), ['base', 'spec', 'warn']);
});

test('the command menus: users get the 10 commands per language; the owner gets the admin ones too; old lists are removed', async () => {
  const { env } = fresh(); await setupCommands(env, true);
  const set = sent('setMyCommands'), def = set.find(c => c.body.scope.type === 'default' && !c.body.language_code), uz = set.find(c => c.body.language_code === 'uz');
  assert.deepEqual(def.body.commands.map(c => c.command), ['start', 'region', 'today', 'tomorrow', 'mountains', 'favorites', 'notifications', 'settings', 'language', 'help']);
  assert.equal(uz.body.commands[0].description, 'Bosh menyu');
  const adm = set.find(c => c.body.scope.type === 'chat' && c.body.scope.chat_id === 111); assert.ok(adm.body.commands.some(c => c.command === 'users') && adm.body.commands.some(c => c.command === 'admin'));
  assert.ok(!def.body.commands.some(c => c.command === 'users'));
  assert.ok(sent('deleteMyCommands').length >= 12, 'the old scopes are cleared');
  calls = []; await onCallback(env, cb(333, 'L:uz')); const own = sent('setMyCommands')[0]; assert.equal(own.body.scope.chat_id, 333); assert.equal(own.body.commands[0].description, 'Bosh menyu');
});

test('admin: only the owner by user ID — commands and taps; the panel and every section work with real data', async () => {
  const { env } = fresh();
  await onMessage(env, msg(333, '/users')); assert.match(lastText(), /только администратору/);
  calls = []; await onCallback(env, cb(333, 'A:users')); assert.match(lastText(), /только администратору/);
  calls = []; await onMessage(env, msg(333, '/admin')); assert.match(lastText(), /только администратору/);
  calls = []; await onMessage(env, msg(111, '/start')); assert.ok(JSON.stringify(lastKb()).includes('A:home'), 'the owner sees the admin button');
  calls = []; await onMessage(env, msg(333, '/start')); assert.ok(!JSON.stringify(lastKb()).includes('A:home'), 'a user does not');
  calls = []; await onCallback(env, cb(333, 'h:ru')); assert.ok(!sent('sendPhoto').length, '«Main menu» does not resend the banner');
  calls = []; await onMessage(env, msg(111, '/admin')); assert.match(lastText(), /Панель администратора/); assert.equal(datas(lastKb()).length, 17);
  for (const s of ['users', 'act', 'pop', 'acc', 'pub', 'del', 'bc', 'data', 'build', 'sched', 'mat', 'srv', 'err', 'chan', 'set', 'cmds']) {
    calls = []; await onCallback(env, cb(111, `A:${s}`)); const t = lastText();
    assert.ok(t && !/undefined|NaN|\[object/.test(t), `${s}: ${t}`);
  }
  calls = []; await onCallback(env, cb(111, 'A:users')); assert.match(lastText(), /Всего в базе: <b>3<\/b>/);
  calls = []; await onCallback(env, cb(111, 'A:pop')); assert.match(lastText(), /Наманган — 3/); assert.match(lastText(), /Туман — 4/);
  calls = []; await onCallback(env, cb(111, 'A:chan')); assert.match(lastText(), /Подписчиков: <b>1234/);
  calls = []; await onCallback(env, cb(111, 'A:acc')); assert.match(lastText(), /не ведётся/);
  for (const c of ['users', 'dyn', 'searches', 'accuracy', 'chan', 'schedule', 'status', 'errors', 'changes', 'yt']) { calls = []; await onMessage(env, msg(111, '/' + c)); assert.ok(lastText(), c); }
  calls = []; await onCallback(env, cb(111, 'A:run:fog_am')); assert.ok(calls.some(c => c.m === 'github' && /fog\.yml/.test(c.url)));
});

test('confirmations: schedule change and pause need a second tap; a token works once', async () => {
  const { db, env } = fresh();
  await onCallback(env, cb(111, 'A:jp:fog_am')); assert.match(lastText(), /Перенести сборку «fog_am» с 06:30 на 07:00/);
  const tok = datas(lastKb())[0]; assert.match(tok, /^AC:/); assert.equal(db.prepare("SELECT v FROM meta WHERE k = 'job_at_fog_am'").get(), undefined);
  await onCallback(env, cb(111, tok)); assert.equal(db.prepare("SELECT v FROM meta WHERE k = 'job_at_fog_am'").get().v, '07:00');
  calls = []; await onCallback(env, cb(111, tok)); assert.match(lastText(), /устарело/);
  await onCallback(env, cb(111, 'A:jt:mountains')); await onCallback(env, cb(111, datas(lastKb())[0]));
  calls = []; const r = await dispatch(env, Date.parse('2026-12-24T08:10:00+05:00')); assert.ok(!r.includes('mountains'), 'paused job is not started');
  calls = []; const r2 = await dispatch(env, Date.parse('2026-12-24T07:05:00+05:00')); assert.match(r2, /fog_am/, 'the new time 07:00 is used');
  calls = []; await onCallback(env, cb(333, tok)); assert.match(lastText(), /только администратору/);
});

test('channel link → only that category, after the language and the check; other settings unchanged', async () => {
  const { db, env } = fresh();
  await onMessage(env, msg(777, '/start sub_fog')); await onCallback(env, cb(777, 'L:ru', { photo: [{}] })); status[777] = 'member';
  calls = []; await onCallback(env, cb(777, 'c:ru')); assert.match(lastText(), /Туман и видимость/); const y = datas(lastKb())[0]; assert.equal(y, 'Y:ru:fog');
  await onCallback(env, cb(777, y)); assert.equal(db.prepare('SELECT cats FROM prefs WHERE chat_id = 777').get().cats, 'fog');
  await onCallback(env, cb(333, 'Nt:ru:mtn')); calls = []; await onMessage(env, msg(333, '/start sub_fog')); await onCallback(env, cb(333, 'Y:ru:fog'));
  assert.equal(db.prepare('SELECT cats FROM prefs WHERE chat_id = 333').get().cats, 'mtn,fog');
  calls = []; await onMessage(env, msg(333, '/start sub_fog')); assert.match(lastText(), /уже получаете/);
});

test('a fog post: the link under it; one note per subscriber with the post link; none for the unsubscribed; none twice', async () => {
  const { db, env } = fresh();
  db.exec("INSERT INTO users (chat_id, lang, sub_ok) VALUES (901, 'uz', 1), (902, 'ru', 0), (903, 'ru', 1)");
  db.exec("CREATE TABLE IF NOT EXISTS prefs (chat_id INTEGER PRIMARY KEY, cats TEXT, terr TEXT, dh INTEGER, dlast TEXT, upd TEXT)");
  db.exec("INSERT INTO prefs (chat_id, cats, terr) VALUES (901, 'fog,mtn', ''), (902, 'fog', ''), (903, 'fog', 'europe'), (333, 'fog,today', 'r1')");
  files = { 'fog.json': { key: '2026-12-24_am', fog: true, caption: '<b>Туман</b>', caption_one: { uz: '<b>Tuman</b>\nFarg‘ona vodiysida tuman. Ko‘rinish 500 m.', ru: '<b>Туман</b>\nТуман в долине. Видимость 500 м.' }, made: '2026-12-24T02:20:00Z', run: '2026-12-23T18:00:00Z', zones: [{}] } };
  assert.equal(await postFog(env, Date.parse('2026-12-24T08:00:00+05:00')), 'posted');
  assert.ok(sent('sendMediaGroup')[0].body.media[0].caption.includes(subLink('fog').trim()));
  const q = db.prepare('SELECT chat_id FROM outq ORDER BY chat_id').all().map(r => r.chat_id); assert.deepEqual(q, [333, 901], 'subscribed + category + territory');
  calls = []; await drain(env, 20000, 0); const notes = sent('sendMessage').filter(c => [333, 901].includes(c.body.chat_id)); assert.equal(notes.length, 2);
  const n901 = notes.find(c => c.body.chat_id === 901); assert.match(n901.body.text, /Yangi nashr/); assert.equal(n901.body.reply_markup.inline_keyboard[0][0].url, 'https://t.me/osmon_obhavo/7');
  assert.ok(!calls.some(c => c.m === 'sendVideo' || c.m === 'sendMediaGroup'), 'no media again');
  db.exec("DELETE FROM meta WHERE k = 'fog_post_2026-12-24_am'"); await postFog(env, Date.parse('2026-12-24T08:30:00+05:00'));
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM outq').get().n, 2, 'no duplicates for the same post');
});

test('broadcast: draft → preview → confirmation → queue → copyMessage; delete a post: confirmation → deleteMessage', async () => {
  const { db, env } = fresh();
  await onCallback(env, cb(111, 'A:bc')); calls = []; await onMessage(env, { ...msg(111, 'Важное сообщение'), message_id: 42 });
  assert.ok(sent('copyMessage').length === 1); const btn = datas(lastKb()); assert.equal(btn.length, 3);
  await onCallback(env, cb(111, btn[0])); assert.match(lastText(), /в очередь: 2 получателей/);
  calls = []; await drain(env, 20000, 0); assert.equal(sent('copyMessage').length, 2); assert.equal(sent('copyMessage')[0].body.message_id, 42);
  db.exec("INSERT INTO meta VALUES ('msg_fog_2026-12-24_am', '[7,8]')");
  calls = []; await onCallback(env, cb(111, 'A:del')); assert.ok(datas(lastKb()).includes('A:delx:fog_2026-12-24_am'));
  await onCallback(env, cb(111, 'A:delx:fog_2026-12-24_am')); assert.match(lastText(), /необратимо/); assert.equal(sent('deleteMessage').length, 0);
  const dt = datas(lastKb())[0]; calls = []; await onCallback(env, cb(111, dt)); assert.deepEqual(sent('deleteMessage').map(c => c.body.message_id), [7, 8]);
});

test('old buttons of the earlier bot: a clear note and the current menu; errors are logged and answered', async () => {
  const { db, env } = fresh();
  await onCallback(env, cb(333, 'MA:ru:countries')); assert.match(lastText(), /Меню обновилось/); assert.equal(lastKb().length, 6);
  const bad = { ...env, DB: { prepare: sql => (/FROM users WHERE chat_id/.test(sql) && /sub_ok, sub_chk/.test(sql) ? (() => { throw new Error('boom'); })() : env.DB.prepare(sql)) } };
  calls = []; await onCallback(bad, cb(333, 'f:ru')); assert.ok(lastText());
});

test('webhook: a secret token is set once; a request without it is refused', async () => {
  const { env } = fresh(); assert.equal(await setupWebhook(env), 'set');
  const sw = sent('setWebhook')[0].body; assert.ok(sw.secret_token.length >= 32); assert.ok(sw.allowed_updates.includes('chat_member'));
  const res = await W.fetch({ method: 'POST', headers: { get: () => 'wrong' }, json: async () => ({ message: msg(333, '/start') }) }, env, null);
  assert.equal(res.status, 403);
  const ok = await W.fetch({ method: 'POST', headers: { get: () => sw.secret_token }, json: async () => ({ message: msg(333, '/start') }) }, env, null);
  assert.equal(ok.status, 200);
});

test('the temperature map: slots 08:30–10:00, 14:30–16:00, 20:30–22:00 Tashkent', async () => {
  const { tempSlot } = await import('../worker.js');
  const at = (h, m) => Date.parse('2026-12-24T00:00:00Z') + ((h - 5) * 60 + m) * 60e3;
  assert.equal(tempSlot(at(8, 29)), null); assert.equal(tempSlot(at(8, 30)), 8); assert.equal(tempSlot(at(9, 59)), 8); assert.equal(tempSlot(at(10, 0)), null);
  assert.equal(tempSlot(at(14, 29)), null); assert.equal(tempSlot(at(14, 30)), 14); assert.equal(tempSlot(at(15, 59)), 14); assert.equal(tempSlot(at(16, 0)), null);
  assert.equal(tempSlot(at(20, 30)), 20); assert.equal(tempSlot(at(21, 59)), 20); assert.equal(tempSlot(at(22, 0)), null);
});

test('the temperature map follows the data: the valid time is the 3-hour step nearest to now', async () => {
  const { tmValid } = await import('../worker.js');
  assert.equal(tmValid(Date.parse('2026-12-24T02:40:00Z')).toISOString(), '2026-12-24T03:00:00.000Z');
  assert.equal(tmValid(Date.parse('2026-12-24T01:20:00Z')).toISOString(), '2026-12-24T00:00:00.000Z');
  assert.equal(tmValid(Date.parse('2026-12-24T22:50:00Z')).toISOString(), '2026-12-25T00:00:00.000Z');
});

test('the temperature post: the owner\'s format — 14 territories, one quote, bold signed decimals, no data kept, min / max', async () => {
  const W = await import('../worker.js'); const { d1 } = await import('./d1.mjs');
  const v = { tc: -8.1, si: -9.4, ji: -9.2, sa: -7.4, fe: -7.4, na: -6.2, an: -7.5, qa: -2.1, su: 0.8, bu: -4.8, nv: -7.4, xo: -16.0, qq: -20.1 };
  const M = { valid: '2026-12-24T03:00Z', made: '2026-12-24T03:20Z', run: '2026-12-23T18:00Z', res: '0p1', obs: Object.fromEntries(Object.entries(v).map(([k, t]) => [k, { t }])) };
  let sent = null; const orig = globalThis.fetch;
  globalThis.fetch = async (u, o) => {
    if (String(u).includes('fact_meta.json')) return new Response(JSON.stringify(M));
    if (String(u).includes('sendPhoto')) { sent = JSON.parse(o.body); return new Response(JSON.stringify({ ok: true, result: { message_id: 1 } })); }
    return new Response(JSON.stringify({ ok: true, result: {} }));
  };
  try {
    const r = await W.postTemp({ DB: d1(), BOT_TOKEN: 'x' }, Date.parse('2026-12-24T03:35:00Z'));
    assert.equal(r, 'posted'); assert.ok(sent.photo.includes('fact_uz.png')); const cap = sent.caption;
    assert.ok(cap.includes('📅 24-dekabr, payshanba\n🕗 Soat 08:00 holatiga\n<blockquote>Toshkent shahri: <b>−8,1°C</b>\nToshkent viloyati: Ma’lumot yo‘q\nSirdaryo viloyati: <b>−9,4°C</b>'), cap);
    assert.ok(cap.includes('Surxondaryo viloyati: <b>+0,8°C</b>'));
    assert.ok(cap.includes('Qoraqalpog‘iston Respublikasi: <b>−20,1°C</b></blockquote>'));
    assert.ok(cap.includes('❄️ Eng past harorat — Nukusda: <b>−20,1°C</b>') && cap.includes('🌡 Eng yuqori harorat — Termizda: <b>+0,8°C</b>'));
    assert.equal((cap.match(/<blockquote>/g) || []).length, 1); assert.ok(!/sovuq|холодно/.test(cap));
    assert.ok(W.tgLen(cap) <= 1024, String(W.tgLen(cap)));
  } finally { globalThis.fetch = orig; }
});
