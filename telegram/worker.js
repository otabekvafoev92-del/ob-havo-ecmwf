// Osmon ob-havo · the Telegram bot @ObHavo_ECMWF_bot (Cloudflare Worker), the new menu of 22.12.2026 (the owner's prompt «Промт на кнопки»).
//
// Main menu:      🇺🇿 Uzbekistan / 🌍 The whole world / 🌍 Europe | 🌏 Asia / 🎬 Today in the regions / 🌐 Language
// Uzbekistan:     🌤 Today's weather / 📅 Weekly forecast (album: temperature, precipitation, clouds) / 🌡 | 🌧 / 💨 / ⬅️ | 🏠
// A territory:    🌡 Temperature | 🌧 Precipitation and clouds / 💨 Wind | 📅 Weekly maps / ⬅️ Back | 🏠 Main menu
// A layer:        🎬 72 hours / 🎬 7 days | 🎬 14 days / ⬅️ Back | 🏠 Main menu          → a video (territory × layer × period × language)
// Weekly maps:    🌡 Temperature | 🌧 Precipitation / ⬅️ Back | 🏠 Main menu               → a picture for the CALENDAR week Monday–Sunday
//
// The territory travels inside every button's data, so it is kept through the nested menus and «Back» always goes one level up.
// Menus are edited in place; a video or a picture comes as a new message with «⬅️ Back | 🏠 Main menu» under it.
// The forecasts come from the repository's branches (FILES below): when a file is not built yet, the user gets a short note in his language.
// The language (uz / ru / en) is kept in D1 (table osmon_lang); the first time it is taken from Telegram's language_code.

export const REPO = 'otabekvafoev92-del/ob-havo-ecmwf';
const RAW = `https://raw.githubusercontent.com/${REPO}`;
export const LANGS = ['uz', 'ru'];   // 22.12.2026 (the owner): Uzbek and Russian only; those who had English choose again
export const TERR = ['uz', 'world', 'europe', 'asia'];
export const LAYERS = ['temp', 'precip', 'wind'];
export const PERIODS = ['72h', '7d', '14d'];
export const WLAYERS = ['temp', 'precip', 'cloud'];

// where each forecast lives: one rule for all, so a new generator only has to write its file under this name
export const FILES = {
  video: (terr, layer, per, L) => `${RAW}/video/${terr}/${layer}_${per}_${L}.mp4`,            // branch «video»
  week: (terr, layer, monday, L) => `${RAW}/week/${terr}/${layer}_${monday}_${L}.png`,        // branch «week», monday = YYYY-MM-DD
  short: L => `${RAW}/short/short_${L}.mp4`,                                                 // branch «short»: today's day or night film
  shortMeta: () => `${RAW}/short/short.json`,                                                // its comment (uz, ru), period and key
  weekMeta: () => `${RAW}/week/week.json`,                                                   // the week the bot shows: monday, captions, publish (weekly.yml)
  fog: L => `${RAW}/fog/fog_${L}.mp4`,                                                       // branch «fog»: the fog film of the period (fog.yml, ECMWF IFS 0.1°)
  fogMeta: () => `${RAW}/fog/fog.json`,                                                      // its key (date_am|pm), run, fog yes/no, captions
  mtn: L => `${RAW}/mountains/mountains_all_${L}.mp4`,                                        // branch «mountains»: the one mountain film (mountains.yml)
  mtnMeta: () => `${RAW}/mountains/mountains.json`,                                          // its day, run, captions, the photo credits
};

export const T = {
  uz: {
    hello: '🌤 <b>Osmon ob-havo</b>\nECMWF prognozlari: video va xaritalar.\nHududni tanlang:', terr: { uz: '🇺🇿 O‘zbekiston', world: '🌍 Butun dunyo', europe: '🌍 Yevropa', asia: '🌏 Osiyo' },
    layer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in va bulutlilik', wind: '💨 Shamol' }, weekly: '📅 Haftalik xaritalar', wk: '📅 Haftalik prognoz', wlayer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in', cloud: '☁️ Bulutlilik' },
    per: { '72h': '🎬 72 soat', '7d': '🎬 7 kun', '14d': '🎬 14 kun' }, back: '⬅️ Orqaga', home: '🏠 Bosh menyu', today: '🌤 Bugungi ob-havo', lang: '🌐 Til · Язык',
    pickLayer: 'Nimani ko‘rsatay?', pickPer: 'Davrni tanlang:', pickW: 'Kalendar hafta (dushanba–yakshanba):', pickLang: 'Tilni tanlang:', langSet: '✅ Til: O‘zbekcha',
    none: '⏳ Bu prognoz hozircha tayyor emas. Birozdan keyin urinib ko‘ring.', week: 'Hafta', vcap: 'Video', src: 'ECMWF IFS · @osmon_obhavo',
    fog: '🌫 Tuman va ko‘rinish', mtn: '🏔 Tog‘larda ob-havo',
  },
  ru: {
    hello: '🌤 <b>Osmon ob-havo</b>\nПрогнозы ECMWF: видео и карты.\nВыберите территорию:', terr: { uz: '🇺🇿 Узбекистан', world: '🌍 Весь мир', europe: '🌍 Европа', asia: '🌏 Азия' },
    layer: { temp: '🌡 Температура', precip: '🌧 Осадки и облачность', wind: '💨 Ветер' }, weekly: '📅 Недельные карты', wk: '📅 Прогноз на неделю', wlayer: { temp: '🌡 Температура', precip: '🌧 Осадки', cloud: '☁️ Облачность' },
    per: { '72h': '🎬 72 часа', '7d': '🎬 7 дней', '14d': '🎬 14 дней' }, back: '⬅️ Назад', home: '🏠 Главное меню', today: '🌤 Погода сегодня', lang: '🌐 Til · Язык',
    pickLayer: 'Что показать?', pickPer: 'Выберите период:', pickW: 'Календарная неделя (понедельник–воскресенье):', pickLang: 'Выберите язык:', langSet: '✅ Язык: русский',
    none: '⏳ Этот прогноз пока не готов. Попробуйте чуть позже.', week: 'Неделя', vcap: 'Видео', src: 'ECMWF IFS · @osmon_obhavo',
    fog: '🌫 Туман и видимость', mtn: '🏔 Погода в горах',
  },
};

/* ---------- the menus: one builder for all (ISO 9241-110: the same words in the same place; two buttons a row) ---------- */
const b = (text, data) => ({ text, callback_data: data });
const nav = (L, back) => [b(T[L].back, back), b(T[L].home, `h:${L}`)];
export function menu(L, kind, terr, layer) {
  const X = T[L];
  if (kind === 'main') return { text: X.hello, kb: [[b(X.terr.uz, `t:${L}:uz`)], [b(X.terr.world, `t:${L}:world`)], [b(X.terr.europe, `t:${L}:europe`), b(X.terr.asia, `t:${L}:asia`)], [b(X.lang, `g:${L}`)]] };
  if (kind === 'terr') return terr === 'uz'
    ? { text: `<b>${X.terr[terr]}</b>\n${X.pickLayer}`, kb: [[b(X.today, `n:${L}`)], [b(X.wk, `k:${L}`)], [b(X.fog, `f:${L}`), b(X.mtn, `m:${L}`)],   // Uzbekistan: today, the week, fog | mountains (23.12.2026)
      [b(X.layer.temp, `l:${L}:${terr}:temp`), b(X.layer.precip, `l:${L}:${terr}:precip`)], [b(X.layer.wind, `l:${L}:${terr}:wind`)], nav(L, `h:${L}`)] }
    : { text: `<b>${X.terr[terr]}</b>\n${X.pickLayer}`, kb: [
      [b(X.layer.temp, `l:${L}:${terr}:temp`), b(X.layer.precip, `l:${L}:${terr}:precip`)],
      [b(X.layer.wind, `l:${L}:${terr}:wind`), b(X.weekly, `w:${L}:${terr}`)], nav(L, `h:${L}`)] };
  if (kind === 'layer') return { text: `<b>${X.terr[terr]} · ${X.layer[layer]}</b>\n${X.pickPer}`, kb: [[b(X.per['72h'], `v:${L}:${terr}:${layer}:72h`)],
    [b(X.per['7d'], `v:${L}:${terr}:${layer}:7d`), b(X.per['14d'], `v:${L}:${terr}:${layer}:14d`)], nav(L, `t:${L}:${terr}`)] };
  if (kind === 'week') { const w = calWeek(); return { text: `<b>${X.terr[terr]} · ${X.weekly}</b>\n${X.pickW}\n📅 ${w.label}`,
    kb: [[b(X.wlayer.temp, `p:${L}:${terr}:temp`), b(X.wlayer.precip, `p:${L}:${terr}:precip`)], nav(L, `t:${L}:${terr}`)] }; }
  if (kind === 'lang') return { text: '🌐 Tilni tanlang · Выберите язык:', kb: [[b('🇺🇿 O‘zbekcha', 'L:uz'), b('🇷🇺 Русский', 'L:ru')]] };
}

/* ---------- the calendar week: Monday–Sunday, the next whole week (on 22.12.2026 → 28.12.2026–03.01.2027); never «the next 7 days» ---------- */
export function calWeek(now = new Date()) {
  const loc = new Date(now.getTime() + 5 * 3600e3), d = new Date(Date.UTC(loc.getUTCFullYear(), loc.getUTCMonth(), loc.getUTCDate()));
  const dow = (d.getUTCDay() + 6) % 7, mon = new Date(d.getTime() + (7 - dow) * 864e5), sun = new Date(mon.getTime() + 6 * 864e5);
  const f = x => `${String(x.getUTCDate()).padStart(2, '0')}.${String(x.getUTCMonth() + 1).padStart(2, '0')}.${x.getUTCFullYear()}`;
  return { monday: mon.toISOString().slice(0, 10), sunday: sun.toISOString().slice(0, 10), label: `${f(mon)}–${f(sun)}` };
}

/* ---------- Telegram, D1 ---------- */
async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null);
  return r ? r.json().catch(() => ({ ok: false })) : { ok: false };
}
let TABLES = null;   // the D1 tables are created once per worker instance, not on every tap
function tables(env) { return TABLES || (TABLES = Promise.all([env.DB.prepare('CREATE TABLE IF NOT EXISTS osmon_lang (chat_id INTEGER PRIMARY KEY, lang TEXT)').run(),
  env.DB.prepare('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)').run()]).catch(e => { TABLES = null; throw e; })); }
async function getLang(env, chat, from) {
  try { await tables(env); const r = await env.DB.prepare('SELECT lang FROM osmon_lang WHERE chat_id = ?1').bind(chat).first();
    if (r && LANGS.includes(r.lang)) return r.lang; if (r) return null; } catch (e) { /* no DB: by Telegram */ }   // null: English (or anything gone) was chosen → the language screen
  const c = (from && from.language_code || '').slice(0, 2); return c === 'uz' ? 'uz' : 'ru';
}
async function setLang(env, chat, L) { try { await env.DB.prepare('INSERT INTO osmon_lang (chat_id, lang) VALUES (?1, ?2) ON CONFLICT(chat_id) DO UPDATE SET lang = ?2').bind(chat, L).run(); } catch (e) { /* no DB */ } }
async function exists(url) { const r = await fetch(url, { method: 'HEAD' }).catch(() => null); return !!(r && r.ok); }

async function show(env, chat, L, m, edit) {
  const body = { chat_id: chat, text: m.text, parse_mode: 'HTML', reply_markup: { inline_keyboard: m.kb } };
  if (edit) { const r = await tg(env, 'editMessageText', { ...body, message_id: edit }); if (r.ok || /not modified/.test(r.description || '')) return r; }
  return tg(env, 'sendMessage', body);
}
// Speed (22.12.2026, the owner: «кнопки должны реагировать быстро»): the first send of a file lets Telegram download it from GitHub (seconds);
// its file_id is then kept in D1 for that version of the file, and every later tap sends Telegram's own copy at once (no download, no HEAD check).
async function media(env, chat, L, kind, url, caption, back, ver) {
  const X = T[L], kb = { inline_keyboard: [nav(L, back)] }, m = kind === 'photo' ? 'sendPhoto' : 'sendVideo', extra = kind === 'video' ? { supports_streaming: true } : {};
  ver = ver || String(Math.floor(Date.now() / 1800e3));   // a fresh file at most every 30 minutes, unless the caller knows its version
  const key = `fid:${url}:${ver}`, fid = await kv(env, key);
  if (fid) { const r = await tg(env, m, { chat_id: chat, [kind]: fid, caption, parse_mode: 'HTML', reply_markup: kb, ...extra }); if (r.ok) return r; }
  if (!(await exists(url))) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: kb });
  const r = await tg(env, m, { chat_id: chat, [kind]: `${url}?v=${ver}`, caption, parse_mode: 'HTML', reply_markup: kb, ...extra });
  if (!r.ok) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: kb });
  const got = r.result && (kind === 'photo' ? (r.result.photo || []).slice(-1)[0] : r.result.video); if (got && got.file_id) await kv(env, key, got.file_id);
  return r;
}

/* ---------- today's weather: the comment, the channel album ---------- */
export const FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot';
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// The information block — the owner's text, word for word — goes under EVERY post, as a (collapsed) quote, inside the caption itself:
// one message, never a second post. Telegram allows 1024 characters in a caption; if the comment would not fit, its last sentences go, never the block.
export const SRC_SHORT = 'ECMWF IFS 0.25° (Open-Meteo)';
export const INFO = {
  uz: src => `ℹ️ Manba: ${src}. Osmon ob havo — mustaqil axborot loyihasi. Ushbu ma’lumotlar O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy prognoz va ogohlantirishlar uchun O‘zgidrometga murojaat qiling.`,
  ru: src => `ℹ️ Источник: ${src}. Osmon ob havo — независимый информационный проект. Представленные данные не являются официальным прогнозом Узгидромета. За официальными прогнозами и предупреждениями обращайтесь в Узгидромет.`,
};
export const CAP = 1024;
export const tgLen = h => h.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').length;   // UTF-16 units, as Telegram counts
const cut = t => { const i = t.replace(/[.!]\s*$/, '').search(/[.!][^.!]*$/); return i > 0 ? t.slice(0, i + 1) : t; };   // drop the last sentence
function fit(build, texts) {
  let T = { ...texts };
  for (let n = 0; n < 12 && tgLen(build(T)) > CAP; n++) {   // every language loses the same last sentence: both say the same
    const U = Object.fromEntries(Object.entries(T).map(([k, v]) => [k, cut(v)])); if (Object.keys(T).every(k => U[k] === T[k])) break; T = U; }
  return build(T);
}
export const capOne = (c, L = 'ru') => fit(T => `<b>${esc(c.head)}</b>\n<blockquote>${esc(T.x)}</blockquote>\n<blockquote expandable>${esc(INFO[L](SRC_SHORT))}</blockquote>\n${FOOT}`, { x: c.text });
export const capBoth = C => fit(T => `<b>${esc(C.uz.head)}</b>\n<blockquote>${esc(T.uz)}</blockquote>\n\n<b>${esc(C.ru.head)}</b>\n<blockquote>${esc(T.ru)}</blockquote>\n\n` +
  `<blockquote expandable>${esc(INFO.uz(SRC_SHORT))}\n\n${esc(INFO.ru(SRC_SHORT))}</blockquote>\n${FOOT}`, { uz: C.uz.text, ru: C.ru.text });
async function shortMeta() { const r = await fetch(`${FILES.shortMeta()}?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null); return r && r.ok ? r.json().catch(() => null) : null; }
async function kv(env, k, v) {
  try { await tables(env);
    if (v === undefined) { const r = await env.DB.prepare('SELECT v FROM meta WHERE k = ?1').bind(k).first(); return r ? r.v : null; }
    await env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(k, v).run(); } catch (e) { return null; }
}
// The channel album (22.12.2026): the bot posts it, as it always did (its own token and schedule) — ONE album, Uzbek first, Russian second,
// the comment in both languages under it, only when both films are built, once per period (D1 meta «short_post_<date>_<day|night>»); then a copy to the owner.
// If GitHub ever posts it itself (the TELEGRAM_BOT_TOKEN secret in post_channel.py), short.json says posted=true and the bot only sends the owner's copy: never a double.
export const CHAN = -1005868797289;
// The channel's windows (23.12.2026, after GitHub started an evening build at 00:15): the DAY film goes out only 05:00–13:00 and the NIGHT film
// only 16:00–24:00 Tashkent time. A build that lands outside its window still updates the bot, but is not posted (a late post is worse than none).
export function inWindow(night, now = Date.now()) { const h = new Date(now + 5 * 3600e3).getUTCHours(); return night ? h >= 16 : h >= 5 && h < 13; }
export async function postShort(env, now = Date.now()) {
  const M = await shortMeta(); if (!M || !M.ok || M.sample || !M.key || !M.files || !M.files.uz || !M.files.ru || !M.comment || !M.comment.uz || !M.comment.ru) return 'not ready';
  if (now - Date.parse(M.made) > 8 * 3600e3) return 'old';
  if (!M.posted && !inWindow(!!M.night, now)) return 'outside window';
  const v = Math.floor(Date.parse(M.made) / 1000);
  const media = ['uz', 'ru'].map((L, i) => ({ type: 'video', media: `${FILES.short(L)}?v=${v}`, supports_streaming: true, width: 1080, height: 1920, ...(i ? {} : { caption: capBoth(M.comment), parse_mode: 'HTML' }) }));
  const pk = 'short_post_w_' + M.key;   // «_w_»: posts made inside the windows (the 00:15 post of 23.12 does not block that morning's)
  if (!M.posted && !(await kv(env, pk))) {
    if (!(await exists(FILES.short('uz'))) || !(await exists(FILES.short('ru')))) return 'files missing';
    await kv(env, pk, 'sending'); const r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media });
    if (!r.ok) { await kv(env, pk, ''); console.log('channel', r.description); return 'error: ' + r.description; }
    await kv(env, pk, new Date().toISOString());
  }
  const ck = 'short_copy_' + M.key, admin = await kv(env, 'admin');
  if (admin && !(await kv(env, ck))) { await kv(env, ck, new Date().toISOString()); const r = await tg(env, 'sendMediaGroup', { chat_id: admin, media }); if (!r.ok) await kv(env, ck, ''); }
  return M.posted ? 'posted by GitHub' : 'posted';
}

// On time (23.12.2026, the owner: «видео должно собираться и отправляться вовремя»). GitHub's own schedule can start hours late, so the bot's clock
// (Cloudflare cron, every 10 minutes, exact) starts the builds itself through the GitHub API — with the GH_DISPATCH secret (a token allowed to run
// this repository's Actions; the owner adds it, it never passes through chat). Each start once per day (D1 meta «disp_…»); GitHub's schedule
// stays as a backup, and short.yml's guard makes a second start a no-op.
export const JOBS = [
  { id: 'short_day', wf: 'short.yml', at: [5, 40], inputs: { when: 'day' } },      // 05:40 → the film ≈ 05:50, the channel ≈ 06:00
  { id: 'short_night', wf: 'short.yml', at: [16, 40], inputs: { when: 'night' } },  // 16:40 → ≈ 17:00
  { id: 'weekly', wf: 'weekly.yml', at: [9, 0], inputs: d => ({ week: 'auto', publish: String(d === 6) }) },   // daily refresh; Saturday = posted
  { id: 'fog_am', wf: 'fog.yml', at: [6, 30], inputs: { slot: 'am' } },               // V5: ≈ 25 min → ≈ 07:00, the channel at 08:00
  { id: 'fog_pm', wf: 'fog.yml', at: [18, 30], inputs: { slot: 'pm' } },              // V5: ≈ 19:00, the channel at 20:00
  { id: 'mountains', wf: 'mountains.yml', at: [8, 0], inputs: { branch: 'mountains' } },   // → ≈ 08:40, the channel at 09:00
];
export function due(job, now = Date.now()) {   // inside the hour after its time, Tashkent
  const t = new Date(now + 5 * 3600e3), m = t.getUTCHours() * 60 + t.getUTCMinutes(), at = job.at[0] * 60 + job.at[1];
  return m >= at && m < at + 60 ? t.toISOString().slice(0, 10) : null;
}
export async function dispatch(env, now = Date.now()) {
  const tok = env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN; if (!tok) return 'no token';   // an older token of the bot, if it already has one
  const out = [];
  for (const j of JOBS) {
    const day = due(j, now); if (!day) continue;
    const k = `disp_${j.id}_${day}`; if (await kv(env, k)) continue;
    const dow = new Date(now + 5 * 3600e3).getUTCDay() || 7, inputs = typeof j.inputs === 'function' ? j.inputs(dow) : j.inputs;
    const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${j.wf}/dispatches`, { method: 'POST',
      headers: { authorization: `Bearer ${tok}`, accept: 'application/vnd.github+json', 'user-agent': 'osmon-bot', 'content-type': 'application/json' },
      body: JSON.stringify({ ref: 'main', inputs }) }).catch(e => ({ ok: false, status: String(e) }));
    if (r.ok) await kv(env, k, new Date(now).toISOString());
    else { console.log('dispatch', j.id, r.status); const fk = `disp_fail_${j.id}_${day}`, admin = await kv(env, 'admin');   // tell the owner once a day
      if (admin && !(await kv(env, fk))) { await kv(env, fk, '1'); await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML',
        text: `⚠️ <b>Сборка не запущена вовремя</b>: ${j.id} (GitHub ответил ${esc(String(r.status))}).\nТокен бота не может запускать задачи GitHub Actions — сработает только резервное расписание GitHub (может опоздать).` }); } }
    out.push(`${j.id}:${r.ok ? 'started' : r.status}`);
  }
  return out.join(' ') || 'nothing due';
}

// The owner's update briefing (22.12.2026: «обновление нужно высылать в бот в виде брифинга — какие данные, во сколько обновились»):
// one short message to the owner for every new build — today's film (twice a day) and the weekly maps — with the data source, the model run,
// the build time and whether it went to the channel. Once per build (D1 meta «brief_…»). Nothing goes to the channel.
const tash = iso => { const d = new Date(Date.parse(iso) + 5 * 3600e3), z = n => String(n).padStart(2, '0'); return `${z(d.getUTCDate())}.${z(d.getUTCMonth() + 1)} ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}`; };
const utc = iso => { const d = new Date(iso), z = n => String(n).padStart(2, '0'); return `${z(d.getUTCDate())}.${z(d.getUTCMonth() + 1)} ${z(d.getUTCHours())}:00 UTC`; };
export function briefShort(M, channel) {
  return `🛰 <b>Обновление данных</b> · ${tash(M.made)} (UTC+5)\n\n🌤 <b>Погода сегодня</b> — ${M.night ? 'ночь' : 'день'}, ${esc(M.date)}\n` +
    `• Данные: ECMWF IFS 0.25° (Open-Meteo)${M.run ? `, прогон ${utc(M.run)}` : ''}\n• Видео собрано: ${tash(M.made)} · uz ${M.files && M.files.uz ? '✓' : '✗'} · ru ${M.files && M.files.ru ? '✓' : '✗'}\n` +
    `• Канал: ${channel}`;
}
export function briefWeek(J, posted) {
  return `🛰 <b>Обновление данных</b> · ${tash(J.made)} (UTC+5)\n\n🗺 <b>Прогноз на неделю</b> — ${esc(J.week[0])} … ${esc(J.week[1])}\n` +
    `• Данные: ECMWF Open Data, IFS HRES 0.25°, прогон ${utc(J.run.replace(/T(\d\d)Z$/, 'T$1:00Z'))}\n• Карты собраны: ${tash(J.made)} · ${J.complete ? 'данные полные ✓' : '⚠ данные неполные'}\n` +
    `• Бот: обновлено ✓\n• Канал: ${posted ? `✓ опубликовано ${tash(posted)}` : 'не публикуется (обновление недели)'}`;
}
async function briefing(env, posted) {
  const admin = await kv(env, 'admin'); if (!admin) return;
  const M = await shortMeta();
  if (M && M.ok && !M.sample && M.key && M.made) {
    const k = 'brief_short_' + M.key + '_' + M.made;
    if (!(await kv(env, k))) { const ch = M.posted || /^posted/.test(posted || '') || (await kv(env, 'short_post_w_' + M.key)) ? '✓ опубликовано' : (inWindow(!!M.night, Date.now()) ? '⏳ ожидает' : '— не публикуется: сборка вне окна (опоздание GitHub)');
      await kv(env, k, '1'); const r = await tg(env, 'sendMessage', { chat_id: admin, text: briefShort(M, ch), parse_mode: 'HTML' }); if (!r.ok) await kv(env, k, ''); }
  }
  const J = await weekMeta();
  if (J && J.made && J.week && J.run) {
    const k = 'brief_week_' + J.made + (J.publish ? '_pub' : '');
    if (!(await kv(env, k))) { const posted = await kv(env, 'week_post_' + J.monday);
      if (J.publish && !(posted && posted !== 'sending')) return;   // wait for the channel post, then one briefing that says so
      await kv(env, k, '1'); const r = await tg(env, 'sendMessage', { chat_id: admin, text: briefWeek(J, posted), parse_mode: 'HTML' }); if (!r.ok) await kv(env, k, ''); }
  }
}

// the bot's name: only the name, no visitor counter (the old bot wrote «· 👥 504» into it) — set once for every language (22.12.2026, the owner)
export const BOT_NAME = 'Osmon ☁️ Ob-havo';
async function botName(env) {
  if ((await kv(env, 'bot_name')) === BOT_NAME) return;
  let ok = true; for (const lc of ['', 'uz', 'ru', 'en']) { const r = await tg(env, 'setMyName', { name: BOT_NAME, ...(lc ? { language_code: lc } : {}) }); ok = ok && r.ok; }
  if (ok) await kv(env, 'bot_name', BOT_NAME);
}

/* ---------- the weekly forecast (approved 22.12.2026): the album of 3 maps in the user's language + the caption, then the menu again ---------- */
async function weekMeta() { const r = await fetch(`${FILES.weekMeta()}?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null); return r && r.ok ? r.json().catch(() => null) : null; }
async function album(env, chat, urls, caption, ver) {   // a media group; Telegram's own copies (file_id) after the first send, like media()
  const keys = urls.map(u => `fid:${u}:${ver}`), fids = await Promise.all(keys.map(k => kv(env, k)));
  const group = (ids) => urls.map((u, i) => ({ type: 'photo', media: ids[i] || `${u}?v=${ver}`, ...(i ? {} : { caption, parse_mode: 'HTML' }) }));
  let r = fids.every(Boolean) ? await tg(env, 'sendMediaGroup', { chat_id: chat, media: group(fids) }) : { ok: false };
  if (!r.ok) { r = await tg(env, 'sendMediaGroup', { chat_id: chat, media: group([]) });
    if (r.ok && Array.isArray(r.result)) await Promise.all(r.result.map((m, i) => m.photo && m.photo.length ? kv(env, keys[i], m.photo.slice(-1)[0].file_id) : null)); }
  return r;
}
export const weekUrls = (J, L) => ['temp', 'precip', 'cloud'].map(x => FILES.week('uz', x, J.monday, L));
async function weekAlbum(env, chat, L) {
  tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
  const J = await weekMeta(), back = { chat_id: chat, reply_markup: { inline_keyboard: [nav(L, `t:${L}:uz`)] } };
  if (!J || !J.monday || !J.caption_one) return tg(env, 'sendMessage', { ...back, text: T[L].none });
  const r = await album(env, chat, weekUrls(J, L), J.caption_one[L], Math.floor(Date.parse(J.made) / 1000));
  if (!r.ok) return tg(env, 'sendMessage', { ...back, text: T[L].none });
  return show(env, chat, L, menu(L, 'terr', 'uz'), 0);   // the menu again, under the album
}
// the channel: once per week, when weekly.yml marked the week publish=true (Saturday: the next week) — the 3 Uzbek maps, one caption in both languages
export async function postWeek(env) {
  const J = await weekMeta(); if (!J || !J.publish || !J.monday || !J.caption || !J.complete) return 'not to post';
  const pk = 'week_post_' + J.monday; if (await kv(env, pk)) return 'already';
  const urls = weekUrls(J, 'uz'); for (const u of urls) if (!(await exists(u))) return 'files missing';   // the channel: the 3 Uzbek maps only, the caption in both languages (owner, 23.12)
  await kv(env, pk, 'sending');
  const v = Math.floor(Date.parse(J.made) / 1000), r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media: urls.map((u, i) => ({ type: 'photo', media: `${u}?v=${v}`, ...(i ? {} : { caption: J.caption, parse_mode: 'HTML' }) })) });
  if (!r.ok) { await kv(env, pk, ''); console.log('week channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date().toISOString()); return 'posted';
}

/* ---------- fog (08:00 and 20:00) and the mountains (09:00), approved 23.12.2026 ---------- */
// Both are built on GitHub (fog.yml, mountains.yml — the bot starts them, JOBS) from ECMWF IFS 0.1° and posted here, in their windows only:
// fog 08:00–10:00 (the morning period) and 20:00–22:00 (the night); the mountains 09:00–11:00. One post each: the Uzbek and the Russian film
// as one album with the analysis in both languages under it; no fog → a short text, no empty film. A build that is not this period's is never
// posted as new (fog.json's key = date_am|pm; mountains.json's today). If nothing is ready by the window's end, the owner is told once.
async function getJson(url) { const r = await fetch(`${url}?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null); return r && r.ok ? r.json().catch(() => null) : null; }
const tday = now => new Date(now + 5 * 3600e3).toISOString().slice(0, 10);
export function fogSlot(now = Date.now()) { const h = new Date(now + 5 * 3600e3).getUTCHours(); return h >= 8 && h < 10 ? 'am' : h >= 20 && h < 22 ? 'pm' : null; }
export function mtnWindow(now = Date.now()) { const h = new Date(now + 5 * 3600e3).getUTCHours(); return h >= 9 && h < 11; }
// Telegram takes a file by URL only up to 20 MB: a larger film is downloaded here and uploaded (multipart, up to 50 MB)
async function sendFilms(env, chat, urls, caption) {
  const media = urls.map((u, i) => ({ type: 'video', media: u, supports_streaming: true, ...(i ? {} : { caption, parse_mode: 'HTML' }) }));
  let r = await tg(env, 'sendMediaGroup', { chat_id: chat, media }); if (r.ok) return r;
  const fd = new FormData(); fd.append('chat_id', String(chat));
  for (let i = 0; i < urls.length; i++) { const f = await fetch(urls[i]).catch(() => null); if (!f || !f.ok) return r; fd.append(`f${i}`, new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), `film_${i}.mp4`); }
  fd.append('media', JSON.stringify(media.map((m, i) => ({ ...m, media: `attach://f${i}` }))));
  const x = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendMediaGroup`, { method: 'POST', body: fd }).catch(() => null);
  return x ? x.json().catch(() => ({ ok: false })) : { ok: false };
}
async function late(env, k, text) { const admin = await kv(env, 'admin'); if (admin && !(await kv(env, k))) { await kv(env, k, '1'); await tg(env, 'sendMessage', { chat_id: admin, text, parse_mode: 'HTML' }); } }
export async function postFog(env, now = Date.now()) {
  const slot = fogSlot(now); if (!slot) return 'outside window';
  const key = `${tday(now)}_${slot}`, pk = 'fog_post_' + key; if (await kv(env, pk)) return 'already';
  const M = await getJson(FILES.fogMeta());
  if (!M || M.demo || M.key !== key || !M.caption) {   // not this period's build: wait; at the window's last half hour, tell the owner
    if (new Date(now + 5 * 3600e3).getUTCHours() % 2 === 1 && new Date(now + 5 * 3600e3).getUTCMinutes() >= 30) await late(env, 'fog_late_' + key, `⚠️ <b>Туман</b> (${slot === 'am' ? '08:00' : '20:00'}): сборка этого периода не готова — пост не опубликован.`);
    return 'not ready';
  }
  await kv(env, pk, 'sending'); const v = Math.floor(Date.parse(M.made) / 1000);
  const r = M.fog ? await sendFilms(env, CHAN, ['uz', 'ru'].map(L => `${FILES.fog(L)}?v=${v}`), M.caption)
    : await tg(env, 'sendMessage', { chat_id: CHAN, text: M.caption, parse_mode: 'HTML' });   // no fog: a short text, no empty film
  if (!r.ok) { await kv(env, pk, ''); console.log('fog channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date(now).toISOString());
  const admin = await kv(env, 'admin');
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🛰 <b>Туман</b> · ${slot === 'am' ? 'утро' : 'вечер'} ${esc(tday(now))}\n• Данные: ECMWF IFS 0,1°, прогон ${utc(M.run)}${M.method && /estimate/.test(M.method) ? ' (видимость — расчётная оценка)' : ''}\n• ${M.fog ? `Зон тумана: ${(M.zones || []).length} — видео в канале ✓` : 'Тумана нет — текст в канале ✓'}` });
  return 'posted';
}
export async function postMountains(env, now = Date.now()) {
  if (!mtnWindow(now)) return 'outside window';
  const day = tday(now), pk = 'mtn_post_' + day; if (await kv(env, pk)) return 'already';
  const M = await getJson(FILES.mtnMeta());
  if (!M || M.sample || M.today !== day || !M.caption) {
    if (new Date(now + 5 * 3600e3).getUTCHours() === 10 && new Date(now + 5 * 3600e3).getUTCMinutes() >= 30) await late(env, 'mtn_late_' + day, '⚠️ <b>Погода в горах</b>: сегодняшнее видео не готово — пост не опубликован.');
    return 'not ready';
  }
  await kv(env, pk, 'sending'); const v = Math.floor(Date.parse(M.made) / 1000);
  const r = await sendFilms(env, CHAN, ['uz', 'ru'].map(L => `${FILES.mtn(L)}?v=${v}`), M.caption);
  if (!r.ok) { await kv(env, pk, ''); console.log('mountains channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date(now).toISOString());
  const admin = await kv(env, 'admin');
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🛰 <b>Погода в горах</b> · ${esc(day)}\n• Данные: ECMWF IFS ${M.res === '0p25' ? '0,25° (резерв)' : '0,1°'}, прогон ${utc(M.run)}\n• Видео uz + ru в канале ✓` });
  return 'posted';
}
async function fogReply(env, chat, L) {
  const M = await getJson(FILES.fogMeta()), back = `t:${L}:uz`;
  if (!M || !M.caption_one) return tg(env, 'sendMessage', { chat_id: chat, text: T[L].none, reply_markup: { inline_keyboard: [nav(L, back)] } });
  if (!M.fog) return tg(env, 'sendMessage', { chat_id: chat, text: M.caption_one[L], parse_mode: 'HTML', reply_markup: { inline_keyboard: [nav(L, back)] } });
  tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return media(env, chat, L, 'video', FILES.fog(L), M.caption_one[L], back, String(Math.floor(Date.parse(M.made) / 1000)));
}
async function mtnReply(env, chat, L) {
  const M = await getJson(FILES.mtnMeta()); tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return media(env, chat, L, 'video', FILES.mtn(L), M && M.caption_one ? M.caption_one[L] : `<b>${T[L].mtn}</b>`, `t:${L}:uz`, M && M.made ? String(Math.floor(Date.parse(M.made) / 1000)) : undefined);
}

/* ---------- one callback router ---------- */
export function answerFor(cb) {   // the tap's answer — returned straight in the webhook's reply, so the button reacts at once
  const p = (cb.data || '').split(':'); return { method: 'answerCallbackQuery', callback_query_id: cb.id, ...(p[0] === 'L' && LANGS.includes(p[1]) ? { text: T[p[1]].langSet } : {}) };
}
export async function onCallback(env, cb, answered = false) {
  const chat = cb.message.chat.id, mid = cb.message.message_id, p = (cb.data || '').split(':'), k = p[0];
  if (!answered) { const { method, ...a } = answerFor(cb); tg(env, method, a); }   // not awaited: the work starts at the same moment
  if (k === 'L' && LANGS.includes(p[1])) { await Promise.all([setLang(env, chat, p[1]), show(env, chat, p[1], menu(p[1], 'main'), mid)]); return; }
  const L = LANGS.includes(p[1]) ? p[1] : await getLang(env, chat, cb.from);
  if (!L) return show(env, chat, 'ru', menu('ru', 'lang'), mid);   // an old English button, or English stored: choose again
  const X = T[L], terr = TERR.includes(p[2]) ? p[2] : 'uz';
  const isMedia = !!(cb.message.video || cb.message.photo);   // from under a video or a picture: a new menu message (a caption cannot become a menu)
  const go = m => show(env, chat, L, m, isMedia ? 0 : mid);
  if (k === 'h') return go(menu(L, 'main'));
  if (k === 'g') return go(menu(L, 'lang'));
  if (k === 't') return go(menu(L, 'terr', terr));
  if (k === 'l' && LAYERS.includes(p[3])) return go(menu(L, 'layer', terr, p[3]));
  if (k === 'w') return go(menu(L, 'week', terr));
  if (k === 'v' && LAYERS.includes(p[3]) && PERIODS.includes(p[4])) {
    tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
    return media(env, chat, L, 'video', FILES.video(terr, p[3], p[4], L), `<b>${X.terr[terr]} · ${X.layer[p[3]]} · ${X.per[p[4]].replace('🎬 ', '')}</b>\n<i>${X.src}</i>`, `l:${L}:${terr}:${p[3]}`);
  }
  if (k === 'p' && WLAYERS.includes(p[3])) {
    const w = calWeek(); tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
    return media(env, chat, L, 'photo', FILES.week(terr, p[3], w.monday, L), `<b>${X.terr[terr]} · ${X.wlayer[p[3]]}</b>\n📅 ${X.week}: ${w.label}\n<i>${X.src}</i>`, `w:${L}:${terr}`);
  }
  if (k === 'k') return weekAlbum(env, chat, L);
  if (k === 'f') return fogReply(env, chat, L);
  if (k === 'm') return mtnReply(env, chat, L);
  if (k === 'n' || k === 's') {   // today's weather: the film already built (day or night), its comment as a quote — nothing is generated on a request
    tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' }); const M = await shortMeta();
    return media(env, chat, L, 'video', FILES.short(L), M && M.comment && M.comment[L] ? capOne(M.comment[L], L) : `<b>${X.today}</b>`, `t:${L}:uz`, M && M.made ? String(Math.floor(Date.parse(M.made) / 1000)) : undefined);
  }
  return go(menu(L, 'main'));
}


/* ---------- security and backup (23.12.2026, the owner: «приоритетно устранить уязвимость … перед обновлением создать резервную копию») ---------- */
// 1) The webhook gets a secret token (Telegram sends it in X-Telegram-Bot-Api-Secret-Token with every update); any request without it is refused,
//    so nobody can post a forged update «from the owner». The secret is made here once and never leaves Telegram and D1.
// 2) The owner is recognised by his Telegram user ID only (ADMIN_IDS of the worker + the owner already stored in D1 meta «admin»), on every command.
// 3) /backup (owner only): every table of the database → one gzip JSON file sent to the owner's private chat (Telegram keeps it), with the row
//    count of every table; the file is decompressed and recounted before it is sent (the restore check). Nothing in the database changes.
export async function ownerIds(env) {
  const s = new Set(String(env.ADMIN_IDS || '').split(/[,\s]+/).filter(x => /^\d+$/.test(x)));
  const o = await kv(env, 'admin'); if (o && /^\d+$/.test(o)) s.add(o); return [...s];
}
export async function isOwner(env, from) { return !!(from && from.id && (await ownerIds(env)).includes(String(from.id))); }
const WH_SECRET = new WeakMap();   // per database binding, memoised per worker instance
export async function whSecret(env) { if (!WH_SECRET.has(env.DB)) WH_SECRET.set(env.DB, (await kv(env, 'wh_secret')) || ''); return WH_SECRET.get(env.DB); }
export async function setupWebhook(env, force = false) {
  if (!force && (await kv(env, 'wh_ver')) === 'wh-1') return 'kept';
  const I = await tg(env, 'getWebhookInfo', {}); if (!I.ok || !I.result || !I.result.url) return 'no webhook url';
  const sec = (await kv(env, 'wh_secret')) || [...crypto.getRandomValues(new Uint8Array(24))].map(x => x.toString(16).padStart(2, '0')).join('');
  await kv(env, 'wh_secret', sec); WH_SECRET.delete(env.DB);
  const r = await tg(env, 'setWebhook', { url: I.result.url, secret_token: sec, allowed_updates: ['message', 'callback_query', 'chat_member', 'my_chat_member'] });
  if (r.ok) { await kv(env, 'wh_ver', 'wh-1'); return 'set'; }
  await kv(env, 'wh_secret', ''); WH_SECRET.delete(env.DB); return 'error: ' + r.description;
}
// the file: gzip JSON Lines — {"table", "schema"} then one {"t", "r"} line per row. Written as streams in PARTS: a part closes after ~50 MB of text
// (Telegram takes a document up to 50 MB), so a table of big rows (the old bot's cached pictures) never fills the memory or one file.
// D1 answers at most 50 MB per query: the pages shrink by themselves for heavy tables (1000 → 1 row).
const PART_TEXT = 50e6;
function partWriter() {
  const cs = new CompressionStream('gzip'), w = cs.writable.getWriter(), out = new Response(cs.readable).arrayBuffer();
  return { w, out, text: 0 };
}
async function page(env, t, off, n) {
  for (;;) {
    try { return { rows: ((await env.DB.prepare(`SELECT * FROM "${t}" LIMIT ${n} OFFSET ${off}`).all()).results || []), n }; }
    catch (e) { if (n > 1 && /exceeded|too large|maximum/i.test(String(e && e.message))) { n = Math.max(1, Math.floor(n / 4)); continue; } throw e; }
  }
}
export async function makeBackup(env, onPart) {
  const tabs = ((await env.DB.prepare("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' ORDER BY name").all()).results || []);
  const enc = new TextEncoder(), counts = {}, made = new Date().toISOString(), parts = []; let P = partWriter(), k = 1;
  const put = async s => { const b = enc.encode(s + '\n'); await P.w.write(b); P.text += b.length; };
  const close = async () => { await P.w.close(); const f = new Uint8Array(await P.out); parts.push(await check(f)); if (onPart) await onPart(f, k, parts[parts.length - 1]); k++; };
  await put(JSON.stringify({ osmon_backup: 1, made, part: k }));
  for (const t of tabs) {
    counts[t.name] = { db: (await env.DB.prepare(`SELECT COUNT(*) AS n FROM "${t.name}"`).first()).n, file: 0 };
    await put(JSON.stringify({ table: t.name, schema: t.sql }));
    let off = 0, n = 1000;
    for (;;) {
      const pg = await page(env, t.name, off, n), r = pg.rows; n = pg.n; if (!r.length) break;
      for (const row of r) {
        await put(JSON.stringify({ t: t.name, r: row })); counts[t.name].file++;
        if (P.text >= (+env.BACKUP_PART_TEXT || PART_TEXT)) { await close(); P = partWriter(); await put(JSON.stringify({ osmon_backup: 1, made, part: k })); }
      }
      off += r.length; if (r.length < n) break;
    }
  }
  await close();
  const seen = {}; for (const p of parts) for (const [t, n] of Object.entries(p.rows)) seen[t] = (seen[t] || 0) + n;
  let ok = true; for (const [n, c] of Object.entries(counts)) { c.check = seen[n] || 0; if (c.check !== c.file || c.file !== c.db) ok = false; }
  return { counts, ok, made, parts: parts.map(p => p.size) };
}
async function check(file) {   // the restore check of one part: decompressed again, every row line counted per table
  const rd = new Blob([file]).stream().pipeThrough(new DecompressionStream('gzip')).pipeThrough(new TextDecoderStream()).getReader(); let buf = '', rows = {};
  for (;;) { const { value, done } = await rd.read(); if (value) buf += value;
    let i; while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); if (line.startsWith('{"t":')) { const t = JSON.parse(line).t; rows[t] = (rows[t] || 0) + 1; } }
    if (done) break; }
  return { size: file.length, rows };
}
export async function sendBackup(env, chat) {
  const stamp = new Date().toISOString().slice(0, 16).replace('T', '_').replace(':', '-'); let sent = 0, fail = '';
  const B = await makeBackup(env, async (f, k, p) => {
    const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', `💾 Часть ${k} · ${(p.size / 1e6).toFixed(1)} МБ`);
    fd.append('document', new Blob([f], { type: 'application/gzip' }), `osmon_db_${stamp}_part${k}.jsonl.gz`);
    const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd }).then(x => x.json()).catch(e => ({ ok: false, description: String(e) }));
    if (r.ok) sent++; else fail = r.description || 'Telegram не принял файл';
  });
  const lines = Object.entries(B.counts).map(([n, c]) => `${c.check === c.db ? '✓' : '✗'} ${n}: ${c.db}`);
  const all = sent === B.parts.length;
  await tg(env, 'sendMessage', { chat_id: chat, text: `💾 <b>Резервная копия базы osmon</b> · ${tash(B.made)} (UTC+5)\nФайлов: ${sent} из ${B.parts.length}${fail ? ` (ошибка: ${esc(fail)})` : ''} · ${(B.parts.reduce((a, x) => a + x, 0) / 1e6).toFixed(1)} МБ\nПроверка восстановления: ${B.ok ? '✓ файлы открыты, все строки на месте' : '✗ расхождение'}\n\n${lines.join('\n')}`.slice(0, 4000), parse_mode: 'HTML' });
  if (all) await kv(env, 'backup_last', JSON.stringify({ made: B.made, ok: B.ok, parts: B.parts, counts: B.counts }));
  return { sent: all, ok: B.ok, size: B.parts.reduce((a, x) => a + x, 0), tables: lines.length, error: fail };
}

export default {
  async fetch(req, env, ctx) {
    if (req.method !== 'POST') return new Response('Osmon bot');
    const sec = await whSecret(env).catch(() => '');   // the secret header: only Telegram knows it
    if (sec && (req.headers && req.headers.get ? req.headers.get('x-telegram-bot-api-secret-token') : null) !== sec) return new Response('forbidden', { status: 403 });
    const u = await req.json().catch(() => null); if (!u) return new Response('ok');
    if (u.callback_query && u.callback_query.message) {   // the answer goes back in this very reply (no extra request); the work runs after it
      const work = onCallback(env, u.callback_query, true).catch(e => console.log('bot', e && e.stack));
      if (ctx && ctx.waitUntil) ctx.waitUntil(work); else await work;
      return new Response(JSON.stringify(answerFor(u.callback_query)), { headers: { 'content-type': 'application/json' } });
    }
    try {
      const m = u.message;
      if (m && m.chat && m.chat.type === 'private') {
        if (/^\/backup(@\w+)?$/.test(m.text || '')) {   // the owner only, checked by his user ID; to anyone else the command does not exist
          if (await isOwner(env, m.from)) {
            await tg(env, 'sendMessage', { chat_id: m.chat.id, text: '💾 Делаю резервную копию базы…' });
            const r = await sendBackup(env, m.chat.id).catch(e => ({ error: String(e && e.message) }));
            if (!r.sent) await tg(env, 'sendMessage', { chat_id: m.chat.id, text: `⚠️ Копия не отправлена: ${r.error || 'Telegram не принял файл'}` });
            return new Response('ok');
          }
        }
        const L = await getLang(env, m.chat.id, m.from);
        await tg(env, 'sendMessage', { chat_id: m.chat.id, text: '🌤', reply_markup: { remove_keyboard: true } }).then(r => r.ok && tg(env, 'deleteMessage', { chat_id: m.chat.id, message_id: r.result.message_id }));   // the old keyboard goes away
        await show(env, m.chat.id, L || 'ru', menu(L || 'ru', L ? 'main' : 'lang'), 0);
      }
    } catch (e) { console.log('bot', e && e.stack); }
    return new Response('ok');
  },
  async scheduled(ev, env, ctx) { ctx.waitUntil((async () => { await setupWebhook(env).catch(e => console.log('webhook', e && e.stack)); await dispatch(env).catch(e => console.log('dispatch', e && e.stack)); await botName(env).catch(() => {}); const p = await postShort(env).catch(e => console.log('post', e && e.stack)); await postWeek(env).catch(e => console.log('week', e && e.stack)); await postFog(env).catch(e => console.log('fog', e && e.stack)); await postMountains(env).catch(e => console.log('mountains', e && e.stack)); await briefing(env, p).catch(e => console.log('brief', e && e.stack)); })()); },
};
