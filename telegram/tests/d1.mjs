// D1 on SQLite (node:sqlite): the production schema of the earlier bot, so the tests run the real SQL of the worker.
import { DatabaseSync } from 'node:sqlite';
export const OLD_SCHEMA = `CREATE TABLE users (chat_id INTEGER PRIMARY KEY, lang TEXT, mode TEXT, name TEXT, seen TEXT, region TEXT, username TEXT, place TEXT, first TEXT, sub_ok INTEGER, sub_at TEXT, sub_chk TEXT, reg TEXT, lat REAL, lon REAL, city TEXT, country TEXT, tz TEXT, loc_ok INTEGER, notif_on INTEGER, p_lat REAL, p_lon REAL, p_city TEXT, p_country TEXT, p_tz TEXT);
  CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT); CREATE TABLE osmon_lang (chat_id INTEGER PRIMARY KEY, lang TEXT);
  CREATE TABLE subs (chat_id INTEGER PRIMARY KEY, title TEXT, type TEXT, region TEXT, lang TEXT, last_run TEXT, added TEXT, post_hour INTEGER, alert_run TEXT);
  CREATE TABLE daily (day TEXT, chat_id INTEGER, PRIMARY KEY (day, chat_id)); CREATE TABLE uses (day TEXT, k TEXT, n INTEGER, PRIMARY KEY (day, k));
  CREATE TABLE searches (day TEXT, q TEXT, found INTEGER, n INTEGER, PRIMARY KEY (day, q));`;
export function d1(seed = '') {
  const db = new DatabaseSync(':memory:'); db.exec(OLD_SCHEMA + seed);
  const stmt = (sql, a = []) => ({
    bind: (...x) => stmt(sql, x),
    first: async () => db.prepare(sql).get(...a) ?? null,
    all: async () => ({ results: db.prepare(sql).all(...a) }),
    run: async () => { db.prepare(sql).run(...a); return {}; },
  });
  return { db, D1: { prepare: sql => stmt(sql) } };
}
// a subscribed member (chat 5) whose channel check is fresh: the old tests are about the menus, not the check
export const member5 = () => `INSERT INTO users (chat_id, sub_ok, sub_chk) VALUES (5, 1, '${new Date().toISOString()}');`;
