// The security release (23.12.2026): the webhook secret, the owner by user ID, the verified database backup — on a SQLite copy of the production schema.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { gunzipSync } from 'node:zlib';
import { d1 } from './d1.mjs';
import W, { setupWebhook, makeBackup, isOwner } from '../worker.js';

let calls = [], docs = [];
globalThis.fetch = async (url, o = {}) => {
  url = String(url); const m = url.split('/').pop();
  if (o.body instanceof FormData) { const f = o.body.get('document'); docs.push({ to: o.body.get('chat_id'), name: f.name, bytes: new Uint8Array(await f.arrayBuffer()), caption: o.body.get('caption') });
    return { json: async () => ({ ok: true, result: { document: { file_id: 'D1' } } }) }; }
  const body = typeof o.body === 'string' ? JSON.parse(o.body) : {}; calls.push({ m, body });
  if (m === 'getWebhookInfo') return { json: async () => ({ ok: true, result: { url: 'https://osmon-bot.example.workers.dev/' } }) };
  return { json: async () => ({ ok: true, result: { message_id: 1 } }) };
};
const seed = `INSERT INTO meta VALUES ('admin', '111'); INSERT INTO users (chat_id, lang, name, seen) VALUES (111, 'ru', 'Owner', '2026-12-20'), (222, 'uz', 'U', '2026-12-21');
  INSERT INTO osmon_lang VALUES (222, 'uz'); INSERT INTO daily VALUES ('2026-12-22', 222); INSERT INTO searches VALUES ('2026-12-21', 'Наманган', 1, 3);`;
const req = (upd, h) => ({ method: 'POST', headers: { get: k => (k === 'x-telegram-bot-api-secret-token' ? h : null) }, json: async () => upd });
const msg = (id, text) => ({ message: { chat: { id, type: 'private' }, from: { id, first_name: 'A' }, text, message_id: 1 } });

test('webhook: the secret is set once with the same address; forged requests are refused, Telegram\'s pass', async () => {
  const { D1 } = d1(seed); const env = { BOT_TOKEN: 'x', DB: D1 };
  assert.equal((await W.fetch(req(msg(222, '/start'), undefined), env, null)).status, 200, 'before the secret: as today');
  assert.equal(await setupWebhook(env), 'set'); assert.equal(await setupWebhook(env), 'kept');
  const s = calls.find(c => c.m === 'setWebhook').body; assert.equal(s.url, 'https://osmon-bot.example.workers.dev/'); assert.ok(s.secret_token.length >= 32);
  assert.equal((await W.fetch(req(msg(111, '/backup'), undefined), env, null)).status, 403);
  assert.equal((await W.fetch(req(msg(111, '/backup'), 'wrong'), env, null)).status, 403);
  docs = []; assert.equal((await W.fetch(req(msg(111, '/backup'), s.secret_token), env, null)).status, 200); assert.equal(docs.length, 1);
});

test('/backup: the owner only (by user ID); every table and row in the file; the restore check; nothing changes in the database', async () => {
  const { db, D1 } = d1(seed); const env = { BOT_TOKEN: 'x', DB: D1 };
  assert.ok(await isOwner(env, { id: 111 })); assert.ok(!(await isOwner(env, { id: 222 }))); assert.ok(await isOwner({ ...env, ADMIN_IDS: '555' }, { id: 555 }));
  docs = []; calls = []; await W.fetch(req(msg(222, '/backup')), env, null); assert.equal(docs.length, 0, 'not for a user'); assert.ok(calls.some(c => c.m === 'sendMessage'));
  const before = JSON.stringify(db.prepare('SELECT * FROM users').all()), metaN = db.prepare('SELECT COUNT(*) AS n FROM meta').get().n;
  docs = []; await W.fetch(req(msg(111, '/backup')), env, null); const d = docs[0];
  assert.equal(d.to, '111'); assert.match(d.name, /^osmon_db_.*\.json\.gz$/); assert.match(d.caption, /проверка восстановления: ✓/);
  const lines = gunzipSync(Buffer.from(d.bytes)).toString().trim().split('\n').map(JSON.parse);
  const rows = t => lines.filter(l => l.t === t).length;
  const N = t => db.prepare(`SELECT COUNT(*) AS n FROM ${t}`).get().n; assert.equal(rows('users'), N('users')); assert.equal(rows('meta'), metaN); assert.equal(rows('searches'), N('searches')); assert.equal(rows('daily'), N('daily'));
  assert.ok(lines.find(l => l.table === 'users').schema.startsWith('CREATE TABLE users'));
  assert.equal(N('users'), JSON.parse(before).length, 'no user lost');
  const B = await makeBackup(env); assert.ok(B.ok); assert.ok(Object.values(B.counts).every(c => c.db === c.file && c.file === c.check));
});
