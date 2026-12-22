// 22.12.2026 (the owner: «удали все кнопки в боте», «сделай GitHub пустым, начать с нуля»): the bot is paused.
// No buttons, no menus, no channel posts, no schedules: every message gets one short note and the old keyboard is removed.
// The full bot of 05–22.12.2026 is in the backup (osmon-code-backup-2026-12-22.bundle, git history of main).
const NOTE = {
  uz: 'Osmon yangilanmoqda — tez orada qaytamiz. 🌤\n📣 Kanal: @osmon_obhavo',
  ru: 'Osmon обновляется — скоро вернёмся. 🌤\n📣 Канал: @osmon_obhavo',
  en: 'Osmon is being updated — back soon. 🌤\n📣 Channel: @osmon_obhavo',
};
const lang = u => { const c = (u && u.language_code || '').slice(0, 2); return c === 'uz' ? 'uz' : c === 'en' ? 'en' : 'ru'; };
async function tg(env, method, body) {
  return fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null);
}
export default {
  async fetch(req, env) {
    if (req.method !== 'POST') return new Response('Osmon: paused');
    const u = await req.json().catch(() => null); if (!u) return new Response('ok');
    const m = u.message || u.edited_message, cb = u.callback_query;
    if (m && m.chat && m.chat.type === 'private') await tg(env, 'sendMessage', { chat_id: m.chat.id, text: NOTE[lang(m.from)], reply_markup: { remove_keyboard: true } });
    if (cb) {
      await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: NOTE[lang(cb.from)].split('\n')[0] });
      if (cb.message) await tg(env, 'editMessageReplyMarkup', { chat_id: cb.message.chat.id, message_id: cb.message.message_id, reply_markup: { inline_keyboard: [] } });
    }
    return new Response('ok');
  },
  async scheduled() { /* paused: nothing runs on the schedule */ },
};
