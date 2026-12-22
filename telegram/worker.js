// Osmon ob-havo · the Telegram bot @ObHavo_ECMWF_bot (Cloudflare Worker), the new menu of 22.12.2026 (the owner's prompt «Промт на кнопки»).
//
// Main menu:      🇺🇿 Uzbekistan / 🌍 The whole world / 🌍 Europe | 🌏 Asia / 🎬 Today in the regions / 🌐 Language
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
export const WLAYERS = ['temp', 'precip'];

// where each forecast lives: one rule for all, so a new generator only has to write its file under this name
export const FILES = {
  video: (terr, layer, per, L) => `${RAW}/video/${terr}/${layer}_${per}_${L}.mp4`,            // branch «video»
  week: (terr, layer, monday, L) => `${RAW}/week/${terr}/${layer}_${monday}_${L}.png`,        // branch «week», monday = YYYY-MM-DD
  short: L => `${RAW}/short/short_${L}.mp4`,                                                 // branch «short»: today's day or night film
  shortMeta: () => `${RAW}/short/short.json`,                                                // its comment (uz, ru), period and key
};

export const T = {
  uz: {
    hello: '🌤 <b>Osmon ob-havo</b>\nECMWF prognozlari: video va xaritalar.\nHududni tanlang:', terr: { uz: '🇺🇿 O‘zbekiston', world: '🌍 Butun dunyo', europe: '🌍 Yevropa', asia: '🌏 Osiyo' },
    layer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in va bulutlilik', wind: '💨 Shamol' }, weekly: '📅 Haftalik xaritalar', wlayer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in' },
    per: { '72h': '🎬 72 soat', '7d': '🎬 7 kun', '14d': '🎬 14 kun' }, back: '⬅️ Orqaga', home: '🏠 Bosh menyu', today: '🌤 Bugungi ob-havo', lang: '🌐 Til · Язык',
    pickLayer: 'Nimani ko‘rsatay?', pickPer: 'Davrni tanlang:', pickW: 'Kalendar hafta (dushanba–yakshanba):', pickLang: 'Tilni tanlang:', langSet: '✅ Til: O‘zbekcha',
    none: '⏳ Bu prognoz hozircha tayyor emas. Birozdan keyin urinib ko‘ring.', week: 'Hafta', vcap: 'Video', src: 'ECMWF IFS · @osmon_obhavo',
  },
  ru: {
    hello: '🌤 <b>Osmon ob-havo</b>\nПрогнозы ECMWF: видео и карты.\nВыберите территорию:', terr: { uz: '🇺🇿 Узбекистан', world: '🌍 Весь мир', europe: '🌍 Европа', asia: '🌏 Азия' },
    layer: { temp: '🌡 Температура', precip: '🌧 Осадки и облачность', wind: '💨 Ветер' }, weekly: '📅 Недельные карты', wlayer: { temp: '🌡 Температура', precip: '🌧 Осадки' },
    per: { '72h': '🎬 72 часа', '7d': '🎬 7 дней', '14d': '🎬 14 дней' }, back: '⬅️ Назад', home: '🏠 Главное меню', today: '🌤 Погода сегодня', lang: '🌐 Til · Язык',
    pickLayer: 'Что показать?', pickPer: 'Выберите период:', pickW: 'Календарная неделя (понедельник–воскресенье):', pickLang: 'Выберите язык:', langSet: '✅ Язык: русский',
    none: '⏳ Этот прогноз пока не готов. Попробуйте чуть позже.', week: 'Неделя', vcap: 'Видео', src: 'ECMWF IFS · @osmon_obhavo',
  },
};

/* ---------- the menus: one builder for all (ISO 9241-110: the same words in the same place; two buttons a row) ---------- */
const b = (text, data) => ({ text, callback_data: data });
const nav = (L, back) => [b(T[L].back, back), b(T[L].home, `h:${L}`)];
export function menu(L, kind, terr, layer) {
  const X = T[L];
  if (kind === 'main') return { text: X.hello, kb: [[b(X.terr.uz, `t:${L}:uz`)], [b(X.terr.world, `t:${L}:world`)], [b(X.terr.europe, `t:${L}:europe`), b(X.terr.asia, `t:${L}:asia`)], [b(X.lang, `g:${L}`)]] };
  if (kind === 'terr') return { text: `<b>${X.terr[terr]}</b>\n${X.pickLayer}`, kb: [...(terr === 'uz' ? [[b(X.today, `n:${L}`)]] : []),   // Uzbekistan: «today's weather» first, the full width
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
async function getLang(env, chat, from) {
  try { await env.DB.prepare('CREATE TABLE IF NOT EXISTS osmon_lang (chat_id INTEGER PRIMARY KEY, lang TEXT)').run(); const r = await env.DB.prepare('SELECT lang FROM osmon_lang WHERE chat_id = ?1').bind(chat).first();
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
async function media(env, chat, L, kind, url, caption, back) {
  const X = T[L], kb = { inline_keyboard: [nav(L, back)] };
  if (!(await exists(url))) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: kb });
  const v = `${url}?v=${Math.floor(Date.now() / 1800e3)}`;   // a fresh file at most every 30 minutes (Telegram caches by URL)
  const r = await tg(env, kind === 'photo' ? 'sendPhoto' : 'sendVideo', { chat_id: chat, [kind]: v, caption, parse_mode: 'HTML', reply_markup: kb, ...(kind === 'video' ? { supports_streaming: true } : {}) });
  return r.ok ? r : tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: kb });
}

/* ---------- today's weather: the comment, the channel album ---------- */
export const FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot';
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export const capOne = c => `<b>${esc(c.head)}</b>\n<blockquote>${esc(c.text)}</blockquote>\n${FOOT}`;
export const capBoth = C => `<b>${esc(C.uz.head)}</b>\n<blockquote>${esc(C.uz.text)}</blockquote>\n\n<b>${esc(C.ru.head)}</b>\n<blockquote>${esc(C.ru.text)}</blockquote>\n\n${FOOT}`;
async function shortMeta() { const r = await fetch(`${FILES.shortMeta()}?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null); return r && r.ok ? r.json().catch(() => null) : null; }
async function kv(env, k, v) {
  try { await env.DB.prepare('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)').run();
    if (v === undefined) { const r = await env.DB.prepare('SELECT v FROM meta WHERE k = ?1').bind(k).first(); return r ? r.v : null; }
    await env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(k, v).run(); } catch (e) { return null; }
}
// The channel album (22.12.2026): the bot posts it, as it always did (its own token and schedule) — ONE album, Uzbek first, Russian second,
// the comment in both languages under it, only when both films are built, once per period (D1 meta «short_post_<date>_<day|night>»); then a copy to the owner.
// If GitHub ever posts it itself (the TELEGRAM_BOT_TOKEN secret in post_channel.py), short.json says posted=true and the bot only sends the owner's copy: never a double.
export const CHAN = -1005868797289;
export async function postShort(env) {
  const M = await shortMeta(); if (!M || !M.ok || M.sample || !M.key || !M.files || !M.files.uz || !M.files.ru || !M.comment || !M.comment.uz || !M.comment.ru) return 'not ready';
  if (Date.now() - Date.parse(M.made) > 8 * 3600e3) return 'old';
  const v = Math.floor(Date.parse(M.made) / 1000);
  const media = ['uz', 'ru'].map((L, i) => ({ type: 'video', media: `${FILES.short(L)}?v=${v}`, supports_streaming: true, width: 1080, height: 1920, ...(i ? {} : { caption: capBoth(M.comment), parse_mode: 'HTML' }) }));
  const pk = 'short_post_' + M.key;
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

// the bot's name: only the name, no visitor counter (the old bot wrote «· 👥 504» into it) — set once for every language (22.12.2026, the owner)
export const BOT_NAME = 'Osmon ☁️ Ob-havo';
async function botName(env) {
  if ((await kv(env, 'bot_name')) === BOT_NAME) return;
  let ok = true; for (const lc of ['', 'uz', 'ru', 'en']) { const r = await tg(env, 'setMyName', { name: BOT_NAME, ...(lc ? { language_code: lc } : {}) }); ok = ok && r.ok; }
  if (ok) await kv(env, 'bot_name', BOT_NAME);
}

/* ---------- one callback router ---------- */
export async function onCallback(env, cb) {
  const chat = cb.message.chat.id, mid = cb.message.message_id, p = (cb.data || '').split(':'), k = p[0];
  if (k === 'L' && LANGS.includes(p[1])) { await setLang(env, chat, p[1]); await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: T[p[1]].langSet }); return show(env, chat, p[1], menu(p[1], 'main'), mid); }
  await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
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
    await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
    return media(env, chat, L, 'video', FILES.video(terr, p[3], p[4], L), `<b>${X.terr[terr]} · ${X.layer[p[3]]} · ${X.per[p[4]].replace('🎬 ', '')}</b>\n<i>${X.src}</i>`, `l:${L}:${terr}:${p[3]}`);
  }
  if (k === 'p' && WLAYERS.includes(p[3])) {
    const w = calWeek(); await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
    return media(env, chat, L, 'photo', FILES.week(terr, p[3], w.monday, L), `<b>${X.terr[terr]} · ${X.wlayer[p[3]]}</b>\n📅 ${X.week}: ${w.label}\n<i>${X.src}</i>`, `w:${L}:${terr}`);
  }
  if (k === 'n' || k === 's') {   // today's weather: the film already built (day or night), its comment as a quote — nothing is generated on a request
    await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' }); const M = await shortMeta();
    return media(env, chat, L, 'video', FILES.short(L), M && M.comment && M.comment[L] ? capOne(M.comment[L]) : `<b>${X.today}</b>`, `t:${L}:uz`);
  }
  return go(menu(L, 'main'));
}

export default {
  async fetch(req, env) {
    if (req.method !== 'POST') return new Response('Osmon bot');
    const u = await req.json().catch(() => null); if (!u) return new Response('ok');
    try {
      if (u.callback_query && u.callback_query.message) await onCallback(env, u.callback_query);
      const m = u.message;
      if (m && m.chat && m.chat.type === 'private') {
        const L = await getLang(env, m.chat.id, m.from);
        await tg(env, 'sendMessage', { chat_id: m.chat.id, text: '🌤', reply_markup: { remove_keyboard: true } }).then(r => r.ok && tg(env, 'deleteMessage', { chat_id: m.chat.id, message_id: r.result.message_id }));   // the old keyboard goes away
        await show(env, m.chat.id, L || 'ru', menu(L || 'ru', L ? 'main' : 'lang'), 0);
      }
    } catch (e) { console.log('bot', e && e.stack); }
    return new Response('ok');
  },
  async scheduled(ev, env, ctx) { ctx.waitUntil((async () => { await botName(env).catch(() => {}); await postShort(env).catch(e => console.log('post', e && e.stack)); })()); },   // every cron run (every 20 min): the channel album once both films are out, then the owner's copy
};
