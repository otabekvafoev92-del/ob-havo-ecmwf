// Osmon Telegram bot (Cloudflare Workers, free plan).
//  • Private chat: /start → language → country/continent → today & tomorrow, by days, 15-day videos, the site as a Mini App.
//  • Groups and channels: add the bot (as admin in a channel) and it posts the forecast by itself after every update
//    every day at the hour the group picked (default 07:00 Tashkent). An admin picks the language, one or several
//    countries and the hour with /sozla (/settings). Each post: 3 videos + today/tomorrow/next days + weather by city.
//  • /help: instructions in Uzbek, Russian and English.
//  • /hit and /stats: anonymous visit counter for the website (daily totals per country and city).
// Everything is read from the website built by GitHub Actions (SITE_URL/prob/manifest.json and the .mp4 files).
// Settings (Workers → Settings): BOT_TOKEN (secret), SITE_URL (variable), D1 database bound as DB,
// cron trigger (e.g. every 20 minutes) for the automatic group posts.
// Connect once: open <worker URL>/setup in a browser (webhook, command menus, bot description).

import * as TXT from './texts.js';  // the texts of the posts (templates, checks): telegram/texts.js
const NAMES = {
  world: { uz: 'Butun dunyo', ru: 'Весь мир', en: 'Whole world' }, EU: { uz: 'Yevropa', ru: 'Европа', en: 'Europe' }, AS: { uz: 'Osiyo', ru: 'Азия', en: 'Asia' },
  AF: { uz: 'Afrika', ru: 'Африка', en: 'Africa' }, NA: { uz: 'Shimoliy Amerika', ru: 'Северная Америка', en: 'North America' },
  SA: { uz: 'Janubiy Amerika', ru: 'Южная Америка', en: 'South America' }, OC: { uz: 'Okeaniya', ru: 'Океания', en: 'Oceania' },
  cis: { uz: 'MDH va Turkiya', ru: 'СНГ и Турция', en: 'CIS and Türkiye' }, UZ: { uz: 'O‘zbekiston', ru: 'Узбекистан', en: 'Uzbekistan' },
  KZ: { uz: 'Qozog‘iston', ru: 'Казахстан', en: 'Kazakhstan' }, KG: { uz: 'Qirg‘iziston', ru: 'Кыргызстан', en: 'Kyrgyzstan' },
  TJ: { uz: 'Tojikiston', ru: 'Таджикистан', en: 'Tajikistan' }, TM: { uz: 'Turkmaniston', ru: 'Туркменистан', en: 'Turkmenistan' },
  AZ: { uz: 'Ozarbayjon', ru: 'Азербайджан', en: 'Azerbaijan' }, AM: { uz: 'Armaniston', ru: 'Армения', en: 'Armenia' },
  BY: { uz: 'Belarus', ru: 'Беларусь', en: 'Belarus' }, MD: { uz: 'Moldova', ru: 'Молдова', en: 'Moldova' },
  RU: { uz: 'Rossiya', ru: 'Россия', en: 'Russia' }, TR: { uz: 'Turkiya', ru: 'Турция', en: 'Türkiye' },
};
const FLAG = { world: '🌍', EU: '🌍', AF: '🌍', AS: '🌏', OC: '🌏', NA: '🌎', SA: '🌎', cis: '🗺', UZ: '🇺🇿', KZ: '🇰🇿', KG: '🇰🇬', TJ: '🇹🇯', TM: '🇹🇲', AZ: '🇦🇿', AM: '🇦🇲', BY: '🇧🇾', MD: '🇲🇩', RU: '🇷🇺', TR: '🇹🇷' };
const GROUPS = [['UZ', 'KZ', 'KG'], ['TJ', 'TM', 'AZ'], ['AM', 'BY', 'MD'], ['RU', 'TR', 'cis'], ['world', 'EU', 'AS'], ['AF', 'NA', 'SA']];
const T = {
  uz: {
    cities: '🏙 Shaharlar', cPick: '🏙 Shaharni tanlang:', cTitle: '🏙 Bugun shaharlarda', time: '⏰ Guruhga prognoz qaysi vaqtda yuborilsin? (Toshkent vaqti)', help: 'ℹ️ Yordam',
    d15: '15 kunlik prognoz', hi: '☀️ <b>Osmon</b> — ob-havo prognozi\nECMWF modellari (IFS va AIFS) asosida 15 kunga.\n\nTilni tanlang:', pick: '📍 Davlat yoki qit’ani tanlang:',
    menu: 'Nimani ko‘rsatay?', today: '⏱ Bugun va ertaga soatma-soat', all: '🎬 15 kunlik video', days: '🗓 15 kun', site: '🗺 Sayt va globus', rep: '📊 Hisobot', menuHint: '⌨️ Barcha bo‘limlar — pastdagi tugmalarda.\n📍 Joylashuvni yuboring yoki shahar nomini yozing, masalan: Namangan', locAsk: '📍 Pastdagi tugmani bosing — joylashuvingiz yuboriladi.',
    back: '↩️ Davlatlar', none: '⏳ Ma’lumot hali tayyor emas, birozdan keyin urinib ko‘ring.', tdy: 'Bugun', tmw: 'Ertaga', next: 'Keyingi kunlar',
    upd: 'Yangilandi', swipe: '🎬 Videoni suring: 🌧 yog‘in · 🌡 harorat · ☁️ bulutlar · 💨 shamol', bot: '🤖 Bot',
    gHi: '👋 Salom! Men har kuni shu yerga ob-havoni video bilan yuboraman.\nGuruh admini: til, davlat va vaqtni tanlang 👇 (/sozla)',
    gSet: '✅ Tayyor! Har kuni soat {time} da (Toshkent vaqti) bu chatga prognoz yuboriladi: <b>{name}</b> ({lang}).\nO‘zgartirish: /sozla', gMulti: '📍 Davlatlarni tanlang (bir nechtasini ham), so‘ng «Tayyor» tugmasini bosing:', done: '✅ Tayyor', gNone: 'Kamida bitta davlatni tanlang.', gAdm: '⚙️ Guruh sozlamalarini faqat shu guruhning admini o‘zgartira oladi. Undan /sozla yozishini so‘rang.', gLang: 'Tilni tanlang:', lang: 'o‘zbekcha',
    pdf: '📄 Yo‘riqnoma (PDF)', adm: '✉️ Adminga yozish', admAsk: '✍️ Bot adminiga xabaringizni yozing (matn, rasm yoki ovozli xabar) — men uni yetkazaman.\nBekor qilish: /cancel', admSent: '✅ Xabaringiz adminga yuborildi. Javob shu chatga keladi.', admAns: '💬 Admin javobi:', admOff: 'Admin hali ulanmagan, keyinroq urinib ko‘ring.', cancel: 'Bekor qilindi.', guideCap: '📄 Osmon bot — to‘liq yo‘riqnoma',
    sub: '🔔 Har kuni', unsub: '🔕 O‘chirish', subAsk: '🔔 {name} prognozini har kuni soat nechada yuboray? (Toshkent vaqti)', subOk: '✅ Har kuni soat {time} da shu yerga prognoz keladi: {name}.\nO‘chirish: menyudagi 🔔 tugmasi.', subOff: '🔕 Kunlik yuborish o‘chirildi.',
  },
  ru: {
    cities: '🏙 Города', cPick: '🏙 Выберите город:', cTitle: '🏙 Сегодня по городам', time: '⏰ Во сколько присылать прогноз в группу? (по Ташкенту)', help: 'ℹ️ Помощь',
    d15: 'прогноз на 15 дней', hi: '☀️ <b>Osmon</b> — прогноз погоды\nна 15 дней по моделям ECMWF (IFS и AIFS).\n\nВыберите язык:', pick: '📍 Выберите страну или континент:',
    menu: 'Что показать?', today: '⏱ Сегодня и завтра по часам', all: '🎬 Видео на 15 дней', days: '🗓 15 дней', site: '🗺 Сайт и глобус', rep: '📊 Отчёт', menuHint: '⌨️ Все разделы — на кнопках внизу.\n📍 Отправьте геолокацию или напишите город, например: Наманган', locAsk: '📍 Нажмите кнопку внизу — бот получит ваше место.',
    back: '↩️ Страны', none: '⏳ Данные ещё не готовы, попробуйте чуть позже.', tdy: 'Сегодня', tmw: 'Завтра', next: 'Дальше',
    upd: 'Обновлено', swipe: '🎬 Листайте видео: 🌧 осадки · 🌡 температура · ☁️ облака · 💨 ветер', bot: '🤖 Бот',
    gHi: '👋 Привет! Я буду каждый день присылать сюда прогноз погоды с видео.\nАдминистратор группы: выберите язык, страны и время 👇 (/settings)',
    gSet: '✅ Готово! Каждый день в {time} (по Ташкенту) в этот чат будет приходить прогноз: <b>{name}</b> ({lang}).\nИзменить: /settings', gMulti: '📍 Отметьте страны (можно несколько) и нажмите «Готово»:', done: '✅ Готово', gNone: 'Отметьте хотя бы одну страну.', gAdm: '⚙️ Настройки меняет только администратор этой группы. Попросите его написать /settings.', gLang: 'Выберите язык:', lang: 'по-русски',
    pdf: '📄 Инструкция (PDF)', adm: '✉️ Написать админу', admAsk: '✍️ Напишите сообщение администратору бота (текст, фото или голосовое) — я передам.\nОтмена: /cancel', admSent: '✅ Сообщение отправлено администратору. Ответ придёт в этот чат.', admAns: '💬 Ответ администратора:', admOff: 'Администратор бота ещё не подключён, попробуйте позже.', cancel: 'Отменено.', guideCap: '📄 Бот Osmon — полная инструкция',
    sub: '🔔 Каждый день', unsub: '🔕 Отключить', subAsk: '🔔 Во сколько каждый день присылать прогноз: {name}? (по Ташкенту)', subOk: '✅ Каждый день в {time} сюда будет приходить прогноз: {name}.\nОтключить — кнопка 🔔 в меню.', subOff: '🔕 Ежедневная рассылка отключена.',
  },
  en: {
    cities: '🏙 Cities', cPick: '🏙 Choose a city:', cTitle: '🏙 Today in the cities', time: '⏰ At what time should the group get the forecast? (Tashkent time)', help: 'ℹ️ Help',
    d15: '15-day forecast', hi: '☀️ <b>Osmon</b> — weather forecast\nfor 15 days from ECMWF models (IFS and AIFS).\n\nChoose a language:', pick: '📍 Choose a country or continent:',
    menu: 'What shall I show?', today: '⏱ Today and tomorrow by the hour', all: '🎬 15-day video', days: '🗓 15 days', site: '🗺 Website and globe', rep: '📊 Report', menuHint: '⌨️ All sections are on the buttons below.\n📍 Send your location or type a city name, e.g.: London', locAsk: '📍 Press the button below — your location will be sent.',
    back: '↩️ Countries', none: '⏳ The data is not ready yet, try again a little later.', tdy: 'Today', tmw: 'Tomorrow', next: 'Next days',
    upd: 'Updated', swipe: '🎬 Swipe the videos: 🌧 precipitation · 🌡 temperature · ☁️ clouds · 💨 wind', bot: '🤖 Bot',
    gHi: '👋 Hello! Every day I will send a weather forecast with videos here.\nGroup admin: choose the language, country and time 👇 (/settings)',
    gSet: '✅ Done! Every day at {time} (Tashkent time) this chat will get the forecast: <b>{name}</b> ({lang}).\nTo change: /settings', gMulti: '📍 Tick the countries (you can pick several) and press «Done»:', done: '✅ Done', gNone: 'Choose at least one country.', gAdm: '⚙️ Only an admin of this group can change the settings. Ask them to type /settings.', gLang: 'Choose a language:', lang: 'English',
    pdf: '📄 Guide (PDF)', adm: '✉️ Write to the admin', admAsk: '✍️ Write your message to the bot admin (text, photo or voice), I will pass it on.\nCancel: /cancel', admSent: '✅ Your message has been sent to the admin. The answer will come to this chat.', admAns: '💬 Answer from the admin:', admOff: 'The bot admin is not connected yet, try later.', cancel: 'Cancelled.', guideCap: '📄 Osmon bot — the full guide',
    sub: '🔔 Every day', unsub: '🔕 Turn off', subAsk: '🔔 At what time shall I send the forecast for {name} every day? (Tashkent time)', subOk: '✅ Every day at {time} the forecast for {name} will come here.\nTo turn it off: the 🔔 button in the menu.', subOff: '🔕 Daily sending is turned off.',
  },
};
const HELP = {
  uz: `ℹ️ <b>Osmon — qanday foydalanish</b>
<i>Ob-havo prognozi: ECMWF modellari (IFS, AIFS)</i>

━━━━━━━━━━━━━━
📍 <b>1. Aynan sizning joyingiz</b>
• «📍 Joyimni yuborish» tugmasi yoki shunchaki shahar nomini yozing
• 🏙 Shaharni tanlash · 🌍 Davlatni almashtirish

⏱ <b>2. Qancha muddatga prognoz</b>
• <b>48 soat</b> — soatma-soat, 3 soatlik qadam, ovozli video va «🗺 Interaktiv xarita»: xaritaga bosing — o‘sha joy ob-havosi
• <b>7 kun</b> — aniq nuqta uchun, meteogramma
• <b>15 kun</b> — uzoq muddatli prognoz, umumiy tendensiya: shahar bo‘yicha va 🎬 video

🌡 <b>3. Hozir va xavf</b>
• 🌡 Bugungi ob-havo — hozir va soatma-soat
• 🌫 Havo sifati — chang, soatma-soat
• ⚠️ Xavfli ob-havo — kuchli yog‘in, chang

🏔 <b>4. Tog‘lar</b>
• Qor, yomg‘ir va yaxshi kunlar — 10 kunlik rasm; 🔔 qor haqida xabar

🔔 <b>5. O‘zi kelsin</b>
• «🔔 Har tongi prognoz» — siz tanlagan vaqtda
• «⏰ Bildirishnomalarim» — nima va soat nechada kelsin
• Bo‘limlar ostidagi «⏰ Avtomatik yuborish» — vaqtni tanlang, bo‘lim o‘zi keladi
• Vaqt — Toshkent vaqti

🎯 <b>6. Ishonch</b>
• «🎯 Prognoz aniqligi» — prognoz haqiqiy ob-havo bilan solishtiriladi
• «🗺 Xarita-sayt va globus» — Telegram ichida ochiladi

━━━━━━━━━━━━━━
👥 <b>Guruh yoki kanalda</b>
1. Botni qo‘shing (kanalda — admin qilib, «xabar yuborish» huquqi bilan)
2. Admin /sozla yozadi: til → davlatlar → «Tayyor» → vaqt
3. Har kuni shu vaqtda har bir davlat uchun post keladi
4. Keyin «⏰ Bu chatga nima yuborilsin» chiqadi (yoki /notify)
• /bugun — guruhda hozirgi prognoz

━━━━━━━━━━━━━━
✉️ Savol yoki taklif — /admin
📄 To‘liq yo‘riqnoma — /guide

<i>Yangilanish — har 3 soatda. Havo sifati — CAMS.</i>`,
  ru: `ℹ️ <b>Osmon — как пользоваться</b>
<i>Прогноз погоды: модели ECMWF (IFS, AIFS)</i>

━━━━━━━━━━━━━━
📍 <b>1. Именно ваше место</b>
• Кнопка «📍 Отправить моё место» или просто напишите название города
• 🏙 Выбрать город · 🌍 Сменить страну

⏱ <b>2. На какой срок прогноз</b>
• <b>48 часов</b> — по часам, шаг 3 часа, видео со звуком и «🗺 Интерактивная карта»: нажмите на карту — погода в этой точке
• <b>7 дней</b> — точечно для вашего места, метеограмма
• <b>15 дней</b> — долгосрочный прогноз, общая тенденция: по городу и 🎬 видео

🌡 <b>3. Сейчас и опасное</b>
• 🌡 Погода на сегодня — сейчас и по часам
• 🌫 Воздух — пыль и качество по часам
• ⚠️ Опасная погода — сильные осадки, пыль

🏔 <b>4. Горы</b>
• Снег, дождь и хорошие дни — картинка на 10 дней; 🔔 сигнал о снеге

🔔 <b>5. Чтобы приходило само</b>
• «🔔 Прогноз каждое утро» — в выбранное вами время
• «⏰ Мои уведомления» — что и во сколько присылать
• «⏰ Присылать автоматически» под разделами — выберите время, раздел придёт сам
• Время — по Ташкенту

🎯 <b>6. Доверие</b>
• «🎯 Точность прогноза» — прогнозы сравниваются с фактом
• «🗺 Карта-сайт и глобус» — открывается прямо в Telegram

━━━━━━━━━━━━━━
👥 <b>В группе или канале</b>
1. Добавьте бота (в канал — администратором с правом публикации)
2. Администратор пишет /settings: язык → страны → «Готово» → время
3. Каждый день в это время по каждой стране приходит пост
4. Затем появится «⏰ Что присылать в этот чат» (или /notify)
• /bugun — прогноз в группу прямо сейчас

━━━━━━━━━━━━━━
✉️ Вопрос или предложение — /admin
📄 Полная инструкция — /guide

<i>Обновление — каждые 3 часа. Качество воздуха — CAMS.</i>`,
  en: `ℹ️ <b>Osmon — how to use it</b>
<i>Weather forecast: ECMWF models (IFS, AIFS)</i>

━━━━━━━━━━━━━━
📍 <b>1. Your exact place</b>
• Tap «📍 Send my location» or just type a city name
• 🏙 Choose a city · 🌍 Change country

⏱ <b>2. How far ahead</b>
• <b>48 hours</b> — by the hour, 3-hour steps, a video with sound and «🗺 Interactive map»: tap the map — the weather at that spot
• <b>7 days</b> — precise for your place, a meteogram
• <b>15 days</b> — long-range, shows the general trend: by city and a 🎬 video

🌡 <b>3. Now and dangerous</b>
• 🌡 Today’s weather — now and by the hour
• 🌫 Air quality — dust and quality by the hour
• ⚠️ Dangerous weather — heavy precipitation, dust

🏔 <b>4. Mountains</b>
• Snow, rain and good days — a 10-day picture; 🔔 snow alerts

🔔 <b>5. Have it come by itself</b>
• «🔔 Forecast every morning» — at the time you choose
• «⏰ My notifications» — what comes and when
• «⏰ Send automatically» under the sections — pick the time, the section arrives by itself
• Time — Tashkent time

🎯 <b>6. Trust</b>
• «🎯 Forecast accuracy» — forecasts compared with what happened
• «🗺 Map website and globe» — opens inside Telegram

━━━━━━━━━━━━━━
👥 <b>In a group or channel</b>
1. Add the bot (in a channel as an admin allowed to post)
2. An admin types /settings: language → countries → «Done» → time
3. Every day at that time a post comes for each country
4. Then «⏰ What to send to this chat» appears (or /notify)
• /bugun — the forecast in the group right now

━━━━━━━━━━━━━━
✉️ Questions or ideas — /admin
📄 Full guide — /guide

<i>Updated every 3 hours. Air quality — CAMS.</i>`,
};
const WD = { uz: ['Yak', 'Dush', 'Sesh', 'Chor', 'Pay', 'Jum', 'Shan'], ru: ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'], en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] };
const PER_TICK = 4;      // groups per cron run (Workers free plan: 50 subrequests per run; a group may want several countries)
const POST_HOUR = 7, TZ = 5;  // default daily post at 07:00 Tashkent; each group can pick its hour (hourly cron)
const HOURS = [6, 7, 8, 9, 10, 12, 15, 18, 20, 21];
const hh = h => `${String(h).padStart(2, '0')}:00`;
const timeKb = (lang, cur) => ({ inline_keyboard: [HOURS.slice(0, 5), HOURS.slice(5)].map(row => row.map(h => ({ text: `${h === cur ? '✅ ' : ''}${hh(h)}`, callback_data: `GH:${lang}:${h}` }))) });
// a stored UTC time shown in Tashkent time: "06.11 12:04"
const tkt = iso => { if (!iso) return '—'; const t = new Date(Date.parse(iso) + TZ * 3600e3); return isNaN(t) ? '—' : `${String(t.getUTCDate()).padStart(2, '0')}.${String(t.getUTCMonth() + 1).padStart(2, '0')} ${String(t.getUTCHours()).padStart(2, '0')}:${String(t.getUTCMinutes()).padStart(2, '0')}`; };
const todayTZ = () => new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10);
const multiKb = (lang, sel) => ({ inline_keyboard: [...GROUPS.map(row => row.map(id => ({ text: `${sel.includes(id) ? '✅' : FLAG[id]} ${NAMES[id][lang]}`, callback_data: `GT:${lang}:${id}` }))), [{ text: T[lang].done, callback_data: `GD:${lang}` }]] });
const regionsOf = s => (s && s.region ? s.region.split(',').filter(r => NAMES[r]) : []);

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (req.method === 'GET' && url.pathname.startsWith('/card/')) {  // the forecast pictures (SVG), fetched by wsrv.nl for Telegram
      const id = url.pathname.slice(6).replace(/\.svg$/, '').replace(/[^0-9a-f]/g, '');
      const row = env.DB ? await env.DB.prepare('SELECT s FROM cards WHERE id = ?1').bind(id).first().catch(() => null) : null;
      return row ? new Response(row.s, { headers: { 'content-type': 'image/svg+xml; charset=utf-8', 'cache-control': 'public, max-age=21600' } }) : new Response('not found', { status: 404 });
    }
    if (url.pathname === '/pv') { ctx.waitUntil(pvTick(env).catch(e => console.log('pv', e && e.stack))); return new Response('ok'); }  // poked by place15.yml when a video is pushed
    if (req.method === 'GET' && url.pathname === '/setup') return setup(env, url);
    if (url.pathname === '/hit' || url.pathname === '/stats') return visits(req, env, url);
    if (req.method === 'GET' && url.pathname === '/invite') return new Response(JSON.stringify(await invite(env, +(url.searchParams.get('n') || 12))), { headers: { 'content-type': 'application/json' } });
    if (req.method === 'GET' && url.pathname === '/jobs') { await db(env); const o = {};  // the progress of the bot's own posting jobs (counters only, no user data)
      for (const k of ['fixmg', 'fixmg_k', 'fixmg_ids', 'fixmg_scan', 'fixsnow2', 'chan_prev_1209', 'radarw_fix_1209', 'run_last_chan', 'fix1209']) o[k] = await kv(env, k);
      for (const k of ['uz7', 'world', 'frost']) { const q = JSON.parse((await kv(env, 'spec_' + k + '_2026-11-29')) || '{}'); o[k + '_mid'] = q.mid || null; }
      const d = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), m = JSON.parse((await kv(env, 'mgv_' + d)) || '{}'); o['mgv_' + d] = { sha: (m.sha || '').slice(0, 7), step: m.step, done: m.done, last_user_batch: !!m.last };
      { const day = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), F = {};  // today's posting flags (no user data): which jobs have run, and the last error of a failed video
        for (const k of ['spec_short_m_', 'spec_short_e_', 'spec_uz7_', 'spec_world_', 'spec_expl_', 'spec_err_short_m_', 'spec_err_short_e_', 'spec_err_uz7_', 'chan_72t_', 'chan_sat_', 'chan_hz_', 'chan_air_', 'chan_radar_', 'chan_us_', 'us_own_', 'mgv_']) { const v = await kv(env, k + day); if (v != null) { try { const j = JSON.parse(v); F[k + day] = typeof j === 'object' && j ? { done: j.done, fid: !!j.fid, mid: !!j.mid, after: j.after } : j; } catch { F[k + day] = String(v).slice(0, 160); } } else F[k + day] = null; }
        F.kb_done = await kv(env, 'kb_pairs_20261206_done'); F.kb_cur = await kv(env, 'kb_pairs_20261206_cur'); o.today = F; o.now = new Date().toISOString(); }
      return new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json' } }); }
    if (req.method === 'GET' && url.pathname === '/flags') { await db(env); const d = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10);  // today's posting flags in ONE query (keys and short values, no user data)
      const r = (await env.DB.prepare("SELECT k, substr(v, 1, 200) AS v FROM meta WHERE (k LIKE ?1 OR k LIKE 'run_last_%') AND k NOT LIKE 'kb%' AND k NOT LIKE 'rxfid%' AND k NOT LIKE 'fid_%' ORDER BY k LIMIT 200").bind('%' + d + '%').all()).results || [];
      return new Response(JSON.stringify({ now: new Date().toISOString(), day: d, flags: r }), { headers: { 'content-type': 'application/json' } }); }
    if (req.method === 'GET' && url.pathname === '/chan') { await db(env); const r = (await env.DB.prepare('SELECT sec, hour, last_day FROM notif WHERE chat_id = ?1 ORDER BY hour').bind(CHAN).all()).results; return new Response(JSON.stringify(r), { headers: { 'content-type': 'application/json' } }); }  // the channel's schedule (sections and hours only)
    if (req.method === 'GET' && url.pathname === '/usage') { await db(env); const q = async sql => (await env.DB.prepare(sql).all().catch(e => ({ results: [{ error: String(e.message) }] }))).results;  // what is used (counts only, no user data)
      const o = { uses: await q("SELECT k, SUM(n) n, COUNT(*) days FROM uses WHERE day >= date('now','-30 day') GROUP BY k ORDER BY n DESC"), uses_since: await q('SELECT MIN(day) d FROM uses'),
        notif: await q('SELECT sec, lang, COUNT(*) n, SUM(chat_id > 0) prv, SUM(chat_id < 0) grp FROM notif GROUP BY sec, lang ORDER BY sec'), users: await q("SELECT lang, COUNT(*) n, SUM(seen >= date('now','-7 day')) active7, SUM(seen >= date('now','-30 day')) active30 FROM users GROUP BY lang"),
        subs: await q('SELECT type, lang, COUNT(*) n FROM subs GROUP BY type, lang'), mtn: await q('SELECT lang, COUNT(*) n FROM mtn GROUP BY lang'), watch: await q('SELECT on_, COUNT(*) n FROM watch GROUP BY on_'),
        places30: await q("SELECT lang, SUM(n) n, COUNT(DISTINCT lat || ',' || lon) places FROM pvq WHERE day >= date('now','-30 day') GROUP BY lang"), searches30: await q("SELECT SUM(n) n, COUNT(*) q FROM searches WHERE day >= date('now','-30 day')"),
        dstat: await q('SELECT * FROM dstat ORDER BY day DESC LIMIT 14'), hits30: await q("SELECT SUM(n) n FROM hits WHERE day >= date('now','-30 day')") };
      return new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json' } }); }
    if (req.method === 'GET' && url.pathname === '/broadcast') { const r = await broadcast(env); return new Response(JSON.stringify(r), { headers: { 'content-type': 'application/json' } }); }
    if (req.method !== 'POST') return new Response('Osmon bot is running. Open /setup once to connect it to Telegram.');
    if (req.headers.get('x-telegram-bot-api-secret-token') !== await secret(env)) return new Response('forbidden', { status: 403 });
    const up = await req.json().catch(() => ({}));
    // answer Telegram at once; sending videos can take longer than its webhook timeout
    ctx.waitUntil(handle(up, env).catch(e => console.log('error', e && e.stack)));
    return new Response('ok');
  },
  async scheduled(ev, env, ctx) {
    // each job on its own, so one failure (or Cloudflare's limit of requests per run) cannot stop the others;
    // the check of the site builds goes first: it is small and it matters most
    const run = async (name, f) => { let res = 'ok'; try { await f(); } catch (e) { console.log(name, e && e.stack); res = 'ERR ' + String((e && e.message) || e).slice(0, 140); } if (ev && ev.cron === WATCH_CRON) { try { await setKv(env, 'run_last_' + name, new Date().toISOString().slice(11, 19) + ' ' + res); } catch (e) { /* the limit of queries per run: the log is not worth more */ } } };   // the last result of each posting job (read by /flags)
    if (ev && ev.cron === WATCH_CRON) return ctx.waitUntil((async () => { await run('start', () => startTick(env)); await run('chan', () => chanTick(env)); await run('chanNotif', () => notifTick(env, false, true)); await run('spec', () => specTick(env));  /* the one-off clean-ups of 07.12 are done and removed: each run has a small budget */ if (new Date().getUTCMinutes() < 20 && ((new Date().getUTCHours() + TZ) % 24) >= 7 && ((new Date().getUTCHours() + TZ) % 24) < 23) await run('watch', () => watchTick(env)); /* the weather watch: hourly, 07–23 Tashkent */ await run('mgram', () => mgramTick(env)); await run('rubric', () => rubricTick(env)); await run('blast', () => blastTick(env)); await run('pre', () => prebuildTick(env)); await run('pv', () => pvTick(env)); await run('sat', () => satTick(env)); })());  // its own runs: the weather at people's places
    ctx.waitUntil((async () => {
      // the channel's posts every 10 minutes (here at :00/:20/:40, the watch run at :10/:30/:50) — first, so nothing waits for them
      await run('repl10', () => replace1210(env));  // once: today's air and fog posts → the new videos
      await run('chanM', () => chanTick(env)); await run('chanNotifM', () => notifTick(env, false, true)); await run('specM', () => specTick(env));
      await run('fix9', () => fixToday1209(env)); await run('rbtn9', () => radarBtnFix1209(env));
      await run('stale', () => staleTick(env));
      await run('health', () => healthTick(env));
      await run('pt', () => ptTick(env));
      await run('pv', () => pvTick(env));
      await run('subsweep', () => subSweepTick(env));
      await run('cpurge', () => cityPurgeTick(env));
      await run('satpurge', () => satPurge(env));  // 20.12.2026: the satellite posts still in the channel are removed
      await run('changes', () => changesTick(env));
      await run('sdesc', () => subsDesc(env));
      const r = await broadcast(env).catch(e => { console.log('broadcast', e && e.stack); return null; });
      if (!r || !r.due) for (const [n, f] of [['alert', alertTick], ['mtn', mtnTick], ['notif', notifTick], ['stats', statsTick], ['backup', backupTick]]) await run(n, () => f(env));
      else await run('notif', () => notifTick(env, true));
      // the satellite is gone (18.12.2026): no more satTick  // the morning auto-send is going: the notifications still go, fewer a run
    })());
  },
};

// the admin's own command menu and buttons: /users, /admin, /yt
const ADMIN_BTN = '👤 Пользователи';
const ADMIN_KB = { inline_keyboard: [[{ text: ADMIN_BTN, callback_data: 'AU:ru' }, { text: '📺 YouTube', callback_data: 'AY:ru' }], [{ text: '📈 Динамика', callback_data: 'AD:ru' }, { text: '🆕 Изменения', callback_data: 'AC:ru' }]] };
// admin: day by day — how many people used the bot, how many were new, site visits, and how many have the daily auto-send on
async function dstatSnap(env) {  // today's subscription counts, kept per day (so unsubscribes show in the history too)
  const one = async q => ((await env.DB.prepare(q).first()) || {}).n || 0;
  const prv = await one("SELECT COUNT(*) AS n FROM subs WHERE type = 'private'"), grp = await one("SELECT COUNT(*) AS n FROM subs WHERE type <> 'private'");
  const mtn = await one('SELECT COUNT(*) AS n FROM mtn'), users = await one('SELECT COUNT(*) AS n FROM users');
  await env.DB.prepare('INSERT INTO dstat (day, prv, grp, mtn, users) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT(day) DO UPDATE SET prv = ?2, grp = ?3, mtn = ?4, users = ?5').bind(todayTZ(), prv, grp, mtn, users).run();
  return { prv, grp, mtn, users };
}
async function sendDynamics(env, chat, n = 14) {
  if (!env.DB) return; await db(env);
  const now = await dstatSnap(env), all = async (q, ...a) => (await env.DB.prepare(q).bind(...a).all()).results;
  const days = []; for (let i = n - 1; i >= 0; i--) days.push(new Date(Date.now() + TZ * 3600e3 - i * 864e5).toISOString().slice(0, 10));
  const from = days[0], map = (rows, k = 'n') => Object.fromEntries(rows.map(r => [r.day, r[k]]));
  const act = map(await all('SELECT day, COUNT(*) AS n FROM daily WHERE day >= ?1 GROUP BY day', from));
  const neu = map(await all(`SELECT date(first, '+${TZ} hours') AS day, COUNT(*) AS n FROM users WHERE first IS NOT NULL AND chat_id > 0 GROUP BY day HAVING day >= ?1`, from));
  let site = {}; try { site = map(await all('SELECT day, SUM(n) AS n FROM hits WHERE day >= ?1 GROUP BY day', from)); } catch (e) { /* no site counter yet */ }
  const snap = Object.fromEntries((await all('SELECT * FROM dstat WHERE day >= ?1', from)).map(r => [r.day, r]));
  // days before the snapshots began: today's subscribers counted by the day they subscribed
  const added = await all(`SELECT date(added, '+${TZ} hours') AS day, type FROM subs WHERE added IS NOT NULL`);
  const subsOn = d => snap[d] ? snap[d].prv + snap[d].grp : added.filter(x => x.day <= d).length;
  const newSubs = map(await all(`SELECT date(added, '+${TZ} hours') AS day, COUNT(*) AS n FROM subs GROUP BY day HAVING day >= ?1`, from));
  const top = Math.max(1, ...days.map(d => act[d] || 0)), bar = v => '█'.repeat(Math.round((v || 0) / top * 8)).padEnd(8, '·');
  const pad = (v, w) => String(v ?? 0).padStart(w);
  const rows = days.map(d => `${d.slice(8, 10)}.${d.slice(5, 7)} ${bar(act[d])}${pad(act[d], 4)}${pad(neu[d], 4)}${pad(site[d], 5)}${pad(subsOn(d), 4)}${newSubs[d] ? '+' + newSubs[d] : ''}`);
  const sum = k => days.reduce((a, d) => a + (k[d] || 0), 0), avg = Math.round(sum(act) / Math.max(1, days.filter(d => act[d]).length));
  const text = [`📈 <b>Динамика за ${n} дней</b> (по Ташкенту)`, '',
    `<pre>${esc(`Дата  Заходили    Нов Сайт  🔔\n${rows.join('\n')}`)}</pre>`,
    `👤 Заходили: в среднем <b>${avg}</b> в день · всего уникальных за период: <b>${((await env.DB.prepare('SELECT COUNT(DISTINCT chat_id) AS n FROM daily WHERE day >= ?1').bind(from).first()) || {}).n || 0}</b>`,
    `🆕 Новых за период: <b>${sum(neu)}</b> · всего пользователей: <b>${now.users}</b>`,
    `🔔 Автоотправка погоды включена: <b>${now.prv + now.grp}</b> (👤 личных ${now.prv} · 👥 групп и каналов ${now.grp})`,
    `❄️ Сигнал о снеге в горах: <b>${now.mtn}</b>`,
    `<i>«Заходили» считается с ${(await env.DB.prepare('SELECT MIN(day) AS d FROM daily').first() || {}).d || 'сегодня'}; столбец 🔔 — сколько подписок было в тот день, «+» — новые подписки.</i>`].join('\n');
  return tg(env, 'sendMessage', { chat_id: chat, text: text.slice(0, 4000), parse_mode: 'HTML',
    reply_markup: { inline_keyboard: [[7, 14, 30].map(k => ({ text: `${k === n ? '✅ ' : ''}${k} дней`, callback_data: `AD:ru:${k}` }))] } });
}
// admin: what changed lately (telegram/changes.json in the repository) and how the last site builds went (GitHub Actions)
async function sendChanges(env, chat) {
  const REPO = 'otabekvafoev92-del/ob-havo-ecmwf', H = { 'User-Agent': 'osmon-bot', Accept: 'application/vnd.github+json' };
  const [ch, runs] = await Promise.all([
    fetch(`https://raw.githubusercontent.com/${REPO}/main/telegram/changes.json?t=${Date.now()}`).then(r => r.ok ? r.json() : null).catch(() => null),
    fetch(`https://api.github.com/repos/${REPO}/actions/runs?per_page=6`, { headers: H }).then(r => r.ok ? r.json() : null).catch(() => null)]);
  const st = { success: '✅ готово', failure: '❌ ошибка', cancelled: '⏭ заменена новой', in_progress: '⏳ идёт', queued: '🕓 в очереди', pending: '🕓 в очереди' };
  const out = ['🆕 <b>Последние изменения</b>', ''];
  for (const it of ((ch && ch.items) || []).slice(0, 12)) out.push(`• <b>${esc(it.d.slice(8, 10) + '.' + it.d.slice(5, 7) + ' ' + it.d.slice(11))}</b> — ${esc(it.t)}`);
  if (!ch) out.push('Список изменений сейчас недоступен.');
  if (runs && runs.workflow_runs) {
    out.push('', '🛠 <b>Сборки сайта и видео</b>');
    for (const r of runs.workflow_runs.slice(0, 5)) {
      const s = r.status === 'completed' ? (st[r.conclusion] || r.conclusion) : (st[r.status] || r.status);
      const mins = r.run_started_at ? Math.max(0, Math.round(((r.status === 'completed' ? Date.parse(r.updated_at) : Date.now()) - Date.parse(r.run_started_at)) / 60000)) : 0;
      out.push(`• ${tkt(r.created_at)} — ${s}${r.status !== 'queued' && mins ? ` · ${mins} мин` : ''} · ${r.event === 'schedule' ? 'по расписанию' : r.event === 'push' ? 'после изменений' : 'вручную'}`);
    }
  }
  return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n').slice(0, 4000), parse_mode: 'HTML', disable_web_page_preview: true });
}
async function adminMenu(env, chat) {
  await tg(env, 'setMyCommands', { scope: { type: 'chat', chat_id: Number(chat) }, commands: [{ command: 'start', description: 'Меню' }, { command: 'region', description: '📍 Выбрать регион' }, { command: 'users', description: '👤 Пользователи бота' }, { command: 'searches', description: '🔎 Что ищут (7 дней)' }, { command: 'accuracy', description: '🎯 Точность прогноза' }, { command: 'admin', description: '👑 Статистика' }, { command: 'yt', description: '📺 Видеообзор для YouTube' }, { command: 'changes', description: '🆕 Последние изменения' }, { command: 'dyn', description: '📈 Динамика по дням' }] });
}
async function setCommands(env) {  // the ☰ command menus (the public one and the groups'); the admin's own is adminMenu
  await tg(env, 'setMyCommands', { commands: [  // ☰ only the basics: everything else is on the keyboard under the input field
    { command: 'start', description: '🔤 Til / Язык / Dil' },
    { command: 'region', description: '📍 Hududni tanlash / Выбрать регион' },
    { command: 'home', description: '🏠 Menyu / Меню (klaviatura / клавиатура)' },
    { command: 'help', description: 'ℹ️ Yordam, PDF / Помощь, PDF' },
    { command: 'admin', description: '✉️ Adminga yozish / Написать админу' }] });
  await tg(env, 'setMyCommands', { scope: { type: 'all_group_chats' }, commands: [{ command: 'sozla', description: 'Davlat va til (adminlar uchun)' }, { command: 'settings', description: 'Страна и язык (для админов)' }, { command: 'bugun', description: 'Bugun va ertaga / Сегодня и завтра' }, { command: 'notify', description: '⏰ Nima yuborilsin / Что присылать (adminlar)' }, { command: 'help', description: 'Yordam / Помощь' }] });
}
async function setup(env, url) {
  { const a = await kv(env, 'admin'); if (a) await adminMenu(env, a); }
  const hook = await tg(env, 'setWebhook', { url: `${url.origin}/`, secret_token: await secret(env), allowed_updates: ['message', 'callback_query', 'my_chat_member', 'channel_post'] });
  await setCommands(env);
  await tg(env, 'setChatMenuButton', { menu_button: { type: 'commands' } });  // ☰ opens the command menu
  await subsDesc(env, true);
  await tg(env, 'setMyDescription', { description: '☀️ Osmon — ob-havo prognozi 15 kunga\n🌧 Yog‘in ehtimoli, 🌡 harorat, ☁️ bulutlar — 10 ta model asosida (ECMWF IFS/AIFS, NOAA GFS/GEFS, DWD ICON/ICON-EPS, UK Met Office, Canada GEPS).\n🌍 Butun dunyo, qit’alar, MDH va Turkiya.\n👥 Guruh yoki kanalga qo‘shing — prognozni o‘zi yuboradi.\n\nПогода на 15 дней по 10 моделям. Добавьте в группу — бот сам будет присылать прогноз.\n\n📢 Kanal / Канал: @osmon_obhavo' });
  const cd = await tg(env, 'setChatDescription', { chat_id: CHAN, description: '☀️ O‘zbekiston va dunyo ob-havosi har kuni: 14 viloyat bo‘yicha 15 kunlik video, tog‘lar, Amirsoy, havo sifati, ogohlantirishlar. ECMWF va 10 ta model.\n🇷🇺 Погода Узбекистана и мира каждый день.\nBot - @ObHavo_ECMWF_bot\nKanal - @osmon_obhavo' });  // the channel's own description (the bot is its admin)
  if (!cd.ok && !/not modified/i.test(cd.description || '')) console.log('channel description', cd.description);
  if (env.DB) await db(env);
  const me = await tg(env, 'getMe', {});
  return new Response(hook.ok ? `OK: @${me.result && me.result.username} is connected. Channel description: ${cd.ok ? 'set' : cd.description}. Open Telegram and send /start.` : `Error: ${JSON.stringify(hook)}`, { headers: { 'content-type': 'text/plain; charset=utf-8' } });
}

// Telegram sends this header with every update (set in /setup): fake updates posted to the worker are refused
async function secret(env) {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode('osmon:' + env.BOT_TOKEN)));
  return [...h].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 48);
}
// the channel's mark: the sun and three open rings of the sky (the logo of @osmon_obhavo), drawn into the SVG cards
const osmonMark = (x, y, size, ink = '#ffffff', op = 1) => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${(size / 100).toFixed(3)})" opacity="${op}"><g fill="none" stroke="${ink}" stroke-width="9" stroke-linecap="round" transform="rotate(-15 50 50)"><circle cx="50" cy="50" r="22" stroke-dasharray="115.19 23.04"/><circle cx="50" cy="50" r="40" stroke-dasharray="209.44 41.89"/></g><circle cx="50" cy="50" r="10" fill="#FFB020"/></g>`;
// under every forecast the bot sends: the bot and the channel (media captions, albums, long texts)
// the two links: ALWAYS the last two paragraphs of a post (one blank line before and between), after the forecast, the notes and the warning; nothing after them
const LINKS = L => { const T = { uz: ['OSMON OB-HAVO kanali', 'Ob-havo prognozi boti'], ru: ['Канал OSMON OB-HAVO', 'Бот с прогнозом погоды'], en: ['OSMON OB-HAVO channel', 'Weather forecast bot'] }[L] || ['OSMON OB-HAVO kanali', 'Ob-havo prognozi boti']; return `📣 ${T[0]}: @osmon_obhavo\n\n🛰️ ${T[1]}: @ObHavo_ECMWF_bot`; };
const stripLinks = t => { let x = String(t || ''); for (let n = 0; n < 6; n++) { const y = x.replace(/\s*\n[^\n]{0,120}@(osmon_obhavo|ObHavo_ECMWF_bot)[^\n]{0,60}\s*$/, ''); if (y === x) break; x = y; } return x.replace(/\s+$/, ''); };
const SIGN1 = '@osmon_obhavo  ·  @ObHavo_ECMWF_bot';  // the signature under every post (one tidy line; the old one was two plain lines)
// every video, picture and forecast text says that this is an unofficial weather service
const DISC = { ru: 'ℹ️ Неофициальный прогноз: это не Узгидромет и не государственный канал. Официальную погоду смотрите в Узгидромете.', uz: 'ℹ️ Norasmiy prognoz: bu O‘zgidromet ham, davlat kanali ham emas. Rasmiy ob-havo uchun O‘zgidrometga murojaat qiling.', en: 'ℹ️ Unofficial forecast: not Uzhydromet and not a state channel. For the official weather, see Uzhydromet.' };
const discLang = t => /[а-яё]/i.test(t) ? 'ru' : /\b(the|and|days?|weather|rain|snow|forecast|clouds?|wind|precipitation|temperature|updated|period|hours?|model)\b/i.test(t) ? 'en' : 'uz';
// the full note (in a quote, collapsed in Telegram when long), in the language of the post; a post with 🇬🇧 (the channel) gets all three
const DISC_FULL = {
  uz: 'ℹ️ Ushbu prognoz rasmiy meteorologik ma’lumot hisoblanmaydi. Ma’lumotlar yetakchi xalqaro meteorologik modellar, birinchi navbatda ECMWF, asosida avtomatik ravishda shakllantiriladi va axborot maqsadida taqdim etiladi. Rasmiy ob-havo ma’lumotlari uchun O‘zgidrometning rasmiy resurslariga murojaat qilishingizni tavsiya etamiz.',
  ru: 'ℹ️ Данный прогноз не является официальным метеорологическим прогнозом. Информация автоматически формируется на основе данных ведущих международных погодных моделей (в первую очередь ECMWF) и предоставляется исключительно в информационных целях. Для получения официальной метеорологической информации рекомендуем обращаться к официальным ресурсам Узгидромета.',
  en: 'ℹ️ This forecast is not an official meteorological forecast. It is generated automatically from the data of leading international weather models (primarily ECMWF) and is provided for informational purposes only. For official meteorological information, please refer to the official resources of Uzhydromet.' };
const quote = (t, html) => html ? `<blockquote${t.length > 330 ? ' expandable' : ''}>${t}</blockquote>` : t;
const sig = (t, max = 1024, lang, html = false) => {
  const own = lang || (t && /🇬🇧|🇷🇺/.test(t) && /🇺🇿/.test(t) ? 'uz' : null);  // a post in three languages gets the links in the first of them
  if (t && t.includes('ℹ️')) { const b0 = stripLinks(t), L0 = own || discLang(b0); return `${b0}\n\n${LINKS(L0)}`; }  // the notice is already there: only the links are put in order, at the very end
  const b = stripLinks(t || '');
  const tri = !b || b.includes('🇬🇧'), L = own || discLang(b), LK = LINKS(L);
  const full = tri ? DISC_FULL.uz : DISC_FULL[L];  // a post in three languages: the notice once, in the first of them
  const short = tri ? DISC.uz : DISC[L];
  const vis = x => html ? x.replace(/<[^>]+>/g, '').replace(/&(amp|lt|gt|quot);/g, '.').length : x.length;  // Telegram counts the visible text, not the tags
  for (const tail of [`\n\n${quote(full, html)}\n\n${LK}`, `\n\n${quote(short, html)}\n\n${LK}`, `\n\n${LK}`]) if (vis(b) + vis(tail) <= max) return b ? `${b}${tail}` : tail.trim();  // the full notice, else the short one, else only the links
  return t;  // too long for the caption: left whole (never cut inside HTML)
};
const qTbl = lines => `<blockquote>${lines.map(l => `<code>${esc(l)}</code>`).join('\n')}</blockquote>`;  // a table as a quote (monospace lines kept, so the columns still line up)
async function notifRowFor(env, chat) {  // the "Notify me about forecasts" row, or null when the person already has them on
  if (!env.DB) return null; const u = await getUser(env, chat); if (!u || u.notif_on === 1 || !u.lang) return null;
  const X = gx(u.lang); return [{ text: X.nbtn, callback_data: `NY:${u.lang}:on` }];
}
// no country flags in the texts of the posts (the translations stay): a flag is two «regional indicator» letters; the buttons keep theirs
const noFlags = t => typeof t === 'string' ? t.replace(/[\u{1F1E6}-\u{1F1FF}]{2}\uFE0F?[ \u00A0]?/gu, '') : t;
const PROMO = '📣 @osmon_obhavo · 🛰️ @ObHavo_ECMWF_bot';  // the channel and the bot, under every channel post
const promo = t => { if (typeof t !== 'string' || /@osmon_obhavo/.test(t)) return t; const ls = t.replace(/\s+$/, '').split('\n'), last = ls[ls.length - 1];
  if (/start=(en|ru)_/.test(last)) return `${ls.join('\n')}\n${PROMO}`; return `${ls.join('\n')}\n\n${PROMO}`; };
// files sent by link are kept by Telegram's file_id after the first send: the next send of the same file is instant (Telegram does not download it again).
// A link with a commit sha in it is a fixed file (kept 30 days); any other link (it may change behind the same address) only for an hour. 10.12.2026 «ускорь отправку видео»
const FID_FIELD = { sendVideo: 'video', sendAnimation: 'animation', sendPhoto: 'photo', sendDocument: 'document', sendAudio: 'audio' };
async function fidKey(url) { const h = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(url)); return 'fid_' + [...new Uint8Array(h)].slice(0, 12).map(b => b.toString(16).padStart(2, '0')).join(''); }
async function tg(env, method, body) {
  const f = FID_FIELD[method]; if (!f || !body || typeof body[f] !== 'string' || !/^https?:\/\//.test(body[f]) || !env.DB) return tgCore(env, method, body);
  const url = body[f], key = await fidKey(url).catch(() => null), ttl = /\/[0-9a-f]{40}\//.test(url) ? 30 * 86400e3 : 3600e3;
  if (key) { const v = await kv(env, key).catch(() => null), m = v && /^(\d+)\|(.+)$/.exec(v);
    if (m && Date.now() - +m[1] < ttl) { const r = await tgCore(env, method, { ...body, [f]: m[2] }); if (r && r.ok) return r; } }
  if (typeof body.chat_id === 'number' && body.chat_id > 0 && f !== 'photo') fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendChatAction`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ chat_id: body.chat_id, action: f === 'document' ? 'upload_document' : 'upload_video' }) }).catch(() => {});
  const r = await tgCore(env, method, body), M = r && r.ok && r.result;
  if (key && M) { const o = M[f] || M.video || M.animation || M.document, id = Array.isArray(o) ? o[o.length - 1] && o[o.length - 1].file_id : o && o.file_id;
    if (id) { await setKv(env, key, `${Date.now()}|${id}`).catch(() => {});
      if (Math.random() < 0.02) await env.DB.prepare("DELETE FROM meta WHERE k LIKE 'fid\\_%' ESCAPE '\\' AND CAST(substr(v, 1, 13) AS INTEGER) < ?1").bind(Date.now() - 31 * 86400e3).run().catch(() => {}); } }
  return r;
}
async function tgCore(env, method, body) {
  if (body && body.nosig && body.chat_id === CHAN && !body.nopromo) {  // a channel post in the new look: the links of the channel and the bot at the end (one line)
    if (typeof body.caption === 'string') body = { ...body, caption: promo(body.caption) };
    else if (typeof body.text === 'string' && /^(sendMessage|editMessageText)$/.test(method)) body = { ...body, text: promo(body.text) };
    else if (method === 'sendMediaGroup' && body.media && body.media[0] && typeof body.media[0].caption === 'string') body = { ...body, media: [{ ...body.media[0], caption: promo(body.media[0].caption) }, ...body.media.slice(1)] };
  }
  if (body && body.nosig) { const { nosig, nopromo, ...rest } = body; const r0 = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(rest) }); return r0.json(); }  // sent as it is: no notice, no links added
  if (body && /^send(Photo|Video|Animation|Document|Audio)$/.test(method) && (typeof body.caption === 'string' || /^send(Video|Animation)$/.test(method))) body = { ...body, caption: sig(body.caption || '', 1024, undefined, body.parse_mode === 'HTML') };
  else if (body && method === 'sendMediaGroup' && Array.isArray(body.media) && body.media[0]) body = { ...body, media: [{ ...body.media[0], caption: sig(body.media[0].caption || '', 1024, undefined, body.media[0].parse_mode === 'HTML') }, ...body.media.slice(1)] };
  else if (body && method === 'sendMessage' && typeof body.text === 'string' && (body.text.length >= 250 || body.chat_id === CHAN) && !(body.reply_markup && body.reply_markup.force_reply)) body = { ...body, text: sig(body.text, 4096, undefined, body.parse_mode === 'HTML') };
  // under every video / picture of the channel: buttons that open the bot and send the regions' weather map at once (/start map_<lang>)
  if (body && body.chat_id === CHAN && /^send(Video|Photo|Animation)$/.test(method) && !body.reply_markup) body = { ...body, reply_markup: { inline_keyboard: [[['uz', '🗺 Viloyatlar'], ['ru', '🗺 Области'], ['en', '🗺 Regions']].map(([l, t]) => ({ text: t, url: `https://t.me/ObHavo_ECMWF_bot?start=map_${l}` }))] } };
  // the bot only (not the channel): under every video and picture sent to a person — "Notify me about forecasts", until they are on
  if (body && typeof body.chat_id === 'number' && body.chat_id > 0 && /^send(Video|Photo)$/.test(method) && !(body.reply_markup && body.reply_markup.keyboard)) {
    const nr = await notifRowFor(env, body.chat_id).catch(() => null);
    if (nr) { const rm = body.reply_markup && body.reply_markup.inline_keyboard ? body.reply_markup : { inline_keyboard: [] }; body = { ...body, reply_markup: { ...rm, inline_keyboard: [...rm.inline_keyboard, nr] } }; }
  }
  if (body && body.reply_markup && body.reply_markup.inline_keyboard && body.reply_markup.inline_keyboard.some(r => r.some(b => /^S:/.test(b.callback_data || '')))) env.__lp = true;  // the language choice is on the screen: no menu notice after it (see handle)
  // no keyboard under the input field any more: the old text-button lists (countries, cities, «warn me») become wide buttons under the message (KT:lang:text → the same as typing that text);
  // only a lone «send my location» button stays what Telegram requires it to be (a one-time keyboard): inside a list it becomes a button that opens that request
  if (body && typeof body.chat_id === 'number' && body.chat_id > 0 && /^sendMessage$/.test(method) && body.reply_markup && Array.isArray(body.reply_markup.keyboard)) {
    const kbd = body.reply_markup.keyboard, all = kbd.flat();
    if (!(all.length === 1 && all[0].request_location)) {
      let L = null; { const uu = await getUser(env, body.chat_id).catch(() => null); L = uu && NAVX[uu.lang] ? uu.lang : null; }
      L = L || 'ru';
      const cut = t => { let o = ''; for (const ch of t) { if (new TextEncoder().encode(`KT:${L}:${o}${ch}`).length > 62) break; o += ch; } return o; };
      const rows = kbd.map(row => row.map(b => b.request_location ? { text: b.text, callback_data: `LQ:${L}` } : { text: b.text, callback_data: `KT:${L}:${cut(b.text)}` }));
      body = { ...body, reply_markup: { inline_keyboard: rows, ...(kbd.some(r => r.length > 1) || body.reply_markup.pairs ? { pairs: true } : {}) } };
    }
  }
  // under a video in a private chat: «📡 Radar»; under a picture: «📊 Reanalysis» (when its data are there); not under the radar / reanalysis themselves
  if (body && typeof body.chat_id === 'number' && body.chat_id > 0 && /^send(Video|Photo)$/.test(method) && !(body.reply_markup && (body.reply_markup.keyboard || body.reply_markup.remove_keyboard))) {
    const ik = (body.reply_markup && body.reply_markup.inline_keyboard) || [], has = re => ik.some(r => r.some(b => re.test(b.callback_data || '')));
    let L = null; for (const r of ik) for (const b of r) { const m = /^\w+:(ru|uz|en)(:|$)/.exec(b.callback_data || ''); if (m) { L = m[1]; break; } }
    if (!L) { const uu = await getUser(env, body.chat_id).catch(() => null); L = uu && RDX[uu.lang] ? uu.lang : null; }
    let row = null;
    if (L && method === 'sendVideo' && !has(/^RX:/) && (await radarInfo(env).catch(() => null))) row = [{ text: RDX[L].btn, callback_data: `RX:${L}` }];
    if (L && method === 'sendPhoto' && !has(/^RA:/) && (await raIndex(env, body.chat_id).catch(() => null))) row = [{ text: RAX[L].btn, callback_data: `RA:${L}` }];
    if (row) body = { ...body, reply_markup: { ...(body.reply_markup || {}), inline_keyboard: [...ik, row] } };
  }
  // every message the bot sends to a person has «⬅️ Back» (to the main menu) as its last button, unless it already has «Back» / «Main menu», is the main menu itself, the language choice, or a reply keyboard
  if (body && typeof body.chat_id === 'number' && body.chat_id > 0 && /^send(Message|Photo|Video|Animation|Document|Audio)$/.test(method)) {
    const rm = body.reply_markup, ik = rm && rm.inline_keyboard, other = rm && (rm.keyboard || rm.remove_keyboard || rm.force_reply);
    if (!other && !(ik && ik.some(r => r.some(b => isHome(b) || isBack(b) || /^(MM|S|LS):/.test(b.callback_data || ''))))) {
      let L = null; for (const r of ik || []) for (const b of r) { const m = /^\w+:(ru|uz|en)(:|$)/.exec(b.callback_data || ''); if (m) { L = m[1]; break; } }
      if (!L) { const uu = await getUser(env, body.chat_id).catch(() => null); L = uu && NAVX[uu.lang] ? uu.lang : null; }
      if (L) body = { ...body, reply_markup: { ...(rm || {}), inline_keyboard: [...(ik || []), [{ text: NAVX[L].back, callback_data: `HM:${L}` }]] } };
    }
  }
  if (body && body.reply_markup && (body.reply_markup.inline_keyboard || body.reply_markup.keyboard)) body = { ...body, reply_markup: dedupeKb(body.reply_markup) };
  if (body && body.reply_markup && body.reply_markup.inline_keyboard && body.chat_id !== CHAN) body = { ...body, reply_markup: vertKb(body.reply_markup) };  // the bot's one look: one wide button per row
  if (body && body.reply_markup && body.reply_markup.keyboard) { const { pairs: kp, ...rmk } = body.reply_markup; body = { ...body, reply_markup: { ...rmk, keyboard: kp ? rmk.keyboard : rmk.keyboard.flatMap(row => row.map(b => [b])) } }; }  // the keyboard under the input field too: one button per row, the order kept
  if (body && body.chat_id === CHAN) { const nl = t => typeof t === 'string' ? t.replace(/(?:🇺🇿|🇷🇺|🇬🇧)?[ \u00A0]*<b>(?:O‘zbekcha|Русский|English)<\/b>[ \u00A0]*\n?/g, '') : t;
    if (typeof body.text === 'string') body = { ...body, text: nl(body.text) }; if (typeof body.caption === 'string') body = { ...body, caption: nl(body.caption) };
    if (Array.isArray(body.media)) body = { ...body, media: body.media.map(m => typeof m.caption === 'string' ? { ...m, caption: nl(m.caption) } : m) }; }
  if (body && /^(sendMessage|editMessageText)$/.test(method) && typeof body.text === 'string') body = { ...body, text: noFlags(body.text) };
  else if (body && /^(send(Photo|Video|Animation|Document|Audio)|editMessageCaption)$/.test(method) && typeof body.caption === 'string') body = { ...body, caption: noFlags(body.caption) };
  else if (body && method === 'sendMediaGroup' && Array.isArray(body.media)) body = { ...body, media: body.media.map(m => typeof m.caption === 'string' ? { ...m, caption: noFlags(m.caption) } : m) };
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  return r.json();
}
// the bot's menus in one look: ONE wide button per row (never two or three side by side), the main actions first, then «Back», «Home» the very last; a long title is shortened to fit one line on a narrow phone; the callbacks are not touched
const isHome = b => /^HM:/.test(b.callback_data || '') || /^🏠/.test(b.text || ''), isBack = b => /^⬅️/.test(b.text || '');
function vertKb(rm) {
  const flat = []; for (const row of rm.inline_keyboard) for (const b of row) flat.push(b.text && b.text.length > 40 ? { ...b, text: b.text.slice(0, 39).replace(/[\s,·:–—-]+$/, '') + '…' } : b);
  const main = flat.filter(b => !isHome(b) && !isBack(b)), back = flat.filter(b => isBack(b) && !isHome(b)), home = flat.filter(isHome);
  if (rm.pairs === 'rd') {  // the regions' list: the regions two in a row (a long name alone), the other buttons wide, the last row «Back · Main menu» together
    const { pairs: _p, ...rest2 } = rm, rows = []; let pend = null;
    const flush = () => { if (pend) { rows.push([pend]); pend = null; } };
    for (const b of main) {
      if (!/^(RD:|RA:\w+:R|FD:\w+:[\w-]+:R)/.test(b.callback_data || '')) { flush(); rows.push([b]); continue; }
      if (pend) { rows.push([pend, b]); pend = null; } else pend = b;
    }
    flush(); const nav = [...back, ...home]; if (nav.length) rows.push(nav.slice(0, 2)); return { ...rest2, inline_keyboard: rows };
  }
  const { pairs, ...rest } = rm;  // pairs: true — the list of cities is in two columns (the rest of the bot: one wide button a row); back and home stay wide
  const mainRows = []; for (let i = 0; i < main.length; i += pairs ? 2 : 1) mainRows.push(main.slice(i, i + (pairs ? 2 : 1)));
  return { ...rest, inline_keyboard: [...mainRows, ...[...back, ...home].map(b => [b])] };
}
// no duplicated buttons in one keyboard: the same action twice (the same callback / link / web page) or the same text twice (the first stays); empty rows go
function dedupeKb(rm) {
  const seen = new Set(), seenT = new Set(), act = b => b.callback_data ? `c:${b.callback_data}` : b.url ? `u:${b.url}` : b.web_app ? `w:${b.web_app.url}` : b.request_location ? 'loc' : '';
  const keep = (rows, inline) => rows.map(row => row.filter(b => {
    const a = act(b), t = String(b.text || '').trim().toLowerCase();
    if (a && seen.has(a)) return false;
    if (t.length > 2 && seenT.has(t) && !b.request_location) return false;
    if (a) seen.add(a); seenT.add(t); return true;
  })).filter(row => row.length);
  if (rm.inline_keyboard) return { ...rm, inline_keyboard: keep(rm.inline_keyboard, true) };
  return { ...rm, keyboard: keep(rm.keyboard, false) };
}
async function manifest(env, fresh) {
  const r = await fetch(`${base(env)}/prob/manifest.json${fresh ? '?t=' + Date.now() : ''}`, { cf: { cacheTtl: fresh ? 0 : 600 } });
  return r.ok ? r.json() : null;
}
const base = env => env.SITE_URL.replace(/\/$/, '');
async function cities(env, id, lang) {
  const r = await fetch(`${base(env)}/prob/cities/${id}_${lang}.json`, { cf: { cacheTtl: 600 } });
  return r.ok ? r.json() : null;
}
// one line per city for today: "⛅ Ташкент: +11°…+16°, дождь маловероятен (24 %)"
async function cityLines(env, id, lang, n = 10) {
  const C = await cities(env, id, lang); if (!C) return '';
  const d = localToday(C.off);
  return C.cities.slice(0, n).map(c => c.days[d]).filter(Boolean).map(t => `${icon(t)} ${esc(t.replace(/, (ясно|переменная облачность|облачно|пасмурно|ochiq havo|qisman bulutli|bulutli|qalin bulutli|açık|parçalı bulutlu|bulutlu|kapalı)\.$/, '.'))}`).join('\n');
}
// the website opens inside Telegram (Mini App): ?view= picks the page, country, language and tab
const site = (env, view) => `${base(env)}/?tg=1&view=${encodeURIComponent(view)}`;
const SHORT = 'https://osmon-obhavo.pages.dev';  // the channel's own address (Cloudflare Pages passing to GitHub Pages): for the links people see and open
const link = (env, view) => `${SHORT}/?view=${encodeURIComponent(view)}`;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/* ---------- keyboards ---------- */
const langKb = (p = 'L') => ({ inline_keyboard: [[{ text: '🇺🇿 O‘zbekcha', callback_data: `${p}:uz` }, { text: '🇷🇺 Русский', callback_data: `${p}:ru` }, { text: '🇬🇧 English', callback_data: `${p}:en` }]] });
const OLK = { uz: '📅 Haftalar va oylar', ru: '📅 Недели и месяцы', en: '📅 Weeks and months' };
// Uzbekistan: the past week, the next two weeks, this and next month and the dust (prob/outlook.py), in segments:
// first a menu of periods, then each period's maps on their own with the same buttons under the last one
const OLA = { ru: { pick: 'Выберите период — пришлю его карты:', all: '📤 Все карты сразу', dust: '🌫' },
              uz: { pick: 'Davrni tanlang — xaritalarini yuboraman:', all: '📤 Barcha xaritalar', dust: '🌫' },
              en: { pick: 'Choose a period — I will send its maps:', all: '📤 All maps', dust: '🌫' } };
const OL_ICON = { past: '⏪', w1: '📆', w2: '📆', m0: '🗓', m1: '🗓', dust: '🌫' };
async function outlookItems(env, lang) {
  const I = await (await fetch(`${base(env)}/prob/outlook/index.json?t=${Date.now()}`)).json().catch(() => null);
  let its = I ? I.items.filter(i => i.lang === lang) : []; if (I && !its.length) its = I.items.filter(i => i.lang === 'ru');
  return { I, its };
}
const ddm = x => `${x.slice(8, 10)}.${x.slice(5, 7)}`;
// the segments as buttons: the past week alone, the two weeks side by side, the two months side by side, the dust, "all at once"
function outlookKb(its, lang, cur) {
  const A = OLA[lang] || OLA.ru, btn = i => ({ text: `${cur === i.key ? '✅' : OL_ICON[i.key] || '📅'} ${i.title}${/^w/.test(i.key) ? ` · ${ddm(i.start)}–${ddm(i.end)}` : ''}`, callback_data: `OP:${lang}:${i.key}` });
  const by = k => its.filter(i => k.includes(i.key)).map(btn), rows = [by(['past']), by(['w1', 'w2']), by(['m0', 'm1']), by(['dust']),
    its.filter(i => !['past', 'w1', 'w2', 'm0', 'm1', 'dust'].includes(i.key)).map(btn)].filter(r => r.length);
  rows.push([{ text: A.all, callback_data: `OA:${lang}` }]);
  rows.push(...weeksKb(lang).inline_keyboard);
  return { inline_keyboard: rows };
}
/* ---------- a week day by day: the ISO weeks within the 15-day forecast, at the user's place (or Tashkent) ---------- */
const WKX = {
  ru: { btn: '📆 Неделя {n} · {a}–{b} по дням', head: 'неделя {n} · {a}–{b}', temp: 'Температура за неделю: от {lo} ночью до {hi} днём', wet: 'Осадки вероятны {n} дн.: {d}', mm: ', всего ~{mm} мм', dry: 'Неделя без заметных осадков',
        part: 'Прогноз по дням есть до {last}; дальше — «📅 Прогноз по декадам».', far: 'Прогноз по дням пока есть только до {last}. Для этой недели смотрите «📅 Недели и месяцы».', pick: '📆 Выберите неделю — пришлю погоду по дням:' },
  uz: { btn: '📆 Hafta {n} · {a}–{b} kunma-kun', head: 'hafta {n} · {a}–{b}', temp: 'Hafta harorati: kechasi {lo} dan kunduzi {hi} gacha', wet: 'Yog‘in ehtimoli {n} kun: {d}', mm: ', jami ~{mm} mm', dry: 'Hafta sezilarli yog‘insiz',
        part: 'Kunma-kun prognoz {last} gacha bor; keyingisi — «📅 O‘n kunliklar prognozi».', far: 'Kunma-kun prognoz hozircha {last} gacha. Bu hafta uchun «📅 Haftalar va oylar»ni ko‘ring.', pick: '📆 Haftani tanlang — kunma-kun ob-havoni yuboraman:' },
  en: { btn: '📆 Week {n} · {a}–{b} day by day', head: 'week {n} · {a}–{b}', temp: 'Temperature this week: from {lo} at night to {hi} by day', wet: 'Precipitation likely on {n} days: {d}', mm: ', about {mm} mm in all', dry: 'A week without notable precipitation',
        part: 'The day-by-day forecast goes up to {last}; after that — the «📅 Forecast by decades».', far: 'The day-by-day forecast only goes up to {last} so far. For this week see «📅 Weeks and months».', pick: '📆 Choose a week — I will send the weather day by day:' } };
const WDL = { uz: ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba'], ru: ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота'], en: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] };
function isoWeek(d) { const t = new Date(d + 'T12:00:00Z'); t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7)); const y0 = Date.UTC(t.getUTCFullYear(), 0, 1); return Math.ceil(((t - y0) / 864e5 + 1) / 7); }
const isoKey = d => { const t = new Date(d + 'T12:00:00Z'); t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7)); return `${isoWeek(d)}-${t.getUTCFullYear()}`; };  // «49-2026»: the week and its ISO year
const dAdd = (d, n) => new Date(Date.parse(d + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
function weeksKb(lang, cur) {  // this ISO week and the next two (the forecast reaches ~15 days)
  const X = WKX[lang] || WKX.ru, today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), dow = new Date(today + 'T12:00:00Z').getUTCDay() || 7, mon = dAdd(today, 1 - dow);
  return { inline_keyboard: [0, 1, 2, 3, 4, 5].map(k => { const a = dAdd(mon, 7 * k), b = dAdd(a, 6);  // six weeks: the first two from the 15-day forecast, then ECMWF EC46
    return [{ text: `${cur === a ? '✅ ' : ''}${X.btn.replace('{n}', isoKey(a)).replace('{a}', ddm(a)).replace('{b}', ddm(b))}`, callback_data: `WK:${lang}:${a}`, ...(cur === a ? {} : { style: 'success' }) }]; }) };
}
async function weekDays(env, chat, lang, a, b) {  // the week's video day by day (Uzbekistan), then the user's place (saved, else Tashkent) day by day
  const u = await getUser(env, chat), pl = u && u.place ? JSON.parse(u.place) : [41.311, 69.279];
  const today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), dow = new Date(a + 'T12:00:00Z').getUTCDay() || 7, mon = dAdd(a, 1 - dow);
  const L = lang === 'uz' ? 'uz' : 'ru', vu = `${EVRAW}/weeks/wk_${isoKey(mon)}_${L}.mp4`;
  if (!b && await fetch(vu, { method: 'HEAD' }).then(r => r.ok).catch(() => false)) {
    await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
    await tg(env, 'sendVideo', { chat_id: chat, video: `${vu}?v=${Math.floor(Date.now() / 3600e3)}`, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML',
      caption: `📆 ${FLAG.UZ} <b>${(WKX[lang] || WKX.ru).head.replace('{n}', isoKey(mon)).replace('{a}', ddm(mon)).replace('{b}', ddm(dAdd(mon, 6)))}</b>` });
    if (a > dAdd(today, 13)) return true;  // beyond the 15-day forecast: the video (EC46) is the answer
  }
  return pointForecast(env, chat, lang, +pl[0], +pl[1], await nearestPlace(env, +pl[0], +pl[1], 8), null, [a, b || dAdd(a, 6)]);
}
// "30.11–06.12", "с 30 ноября по 6 декабря", "30 noyabr – 6 dekabr", "неделя", "следующая неделя", "неделя 49"
const MON_RX = [['янв', 'yanv', 'oca', 'jan'], ['фев', 'fev', 'şub', 'feb'], ['мар', 'mart', 'mar', 'mar'], ['апр', 'apr', 'nis', 'apr'], ['ма[йя]', 'may', 'mayıs', 'may'], ['июн', 'iyun', 'haz', 'jun'], ['июл', 'iyul', 'tem', 'jul'], ['авг', 'avg', 'ağu', 'aug'], ['сен', 'sen', 'eyl', 'sep'], ['окт', 'okt', 'eki', 'oct'], ['ноя', 'noy', 'kas', 'nov'], ['дек', 'dek', 'ara', 'dec']];
function parseRange(text) {
  const t = text.toLowerCase().replace(/ё/g, 'е'), today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), Y = +today.slice(0, 4);
  const dow = new Date(today + 'T12:00:00Z').getUTCDay() || 7, mon = dAdd(today, 1 - dow);
  const mk = (d, m) => { let y = Y; const s = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`; if (s < dAdd(today, -60)) y++; return `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`; };
  let m = t.match(/(\d{1,2})[./](\d{1,2})\D{1,12}?(\d{1,2})[./](\d{1,2})/);
  if (m) return [mk(+m[1], +m[2]), mk(+m[3], +m[4])];
  const mon_ = w => MON_RX.findIndex(v => v.some(x => new RegExp('^' + x).test(w))) + 1;
  m = t.match(/(\d{1,2})\s*([a-zа-яʻ‘'ğışçöü]+)?\s*(?:-|–|—|по|до|gacha|dan|\.\.)\s*(\d{1,2})\s+([a-zа-яʻ‘'ğışçöü]+)/);
  if (m && mon_(m[4])) { const m2 = mon_(m[4]), m1 = m[2] && mon_(m[2]) ? mon_(m[2]) : m2; return [mk(+m[1], m1), mk(+m[3], m2)]; }
  if (/(неделя|недел[юи]|hafta|week)\s*(\d{1,2})\b/.test(t)) { const n = +t.match(/(неделя|недел[юи]|hafta|week)\s*(\d{1,2})/)[2], a = dAdd(mon, 7 * (n - isoWeek(mon))); return [a, dAdd(a, 6)]; }
  if (/(\d{1,2})\s*-?\s*hafta/.test(t)) { const n = +t.match(/(\d{1,2})\s*-?\s*hafta/)[1], a = dAdd(mon, 7 * (n - isoWeek(mon))); return [a, dAdd(a, 6)]; }
  if (/(следующ[а-я]* недел|keyingi hafta|через неделю|next week)/.test(t)) return [dAdd(mon, 7), dAdd(mon, 13)];
  if (/^(эта |на |погода на )?(недел[яюи]|hafta|bu hafta|this week|week)$/.test(t.trim())) return [mon, dAdd(mon, 6)];
  return null;
}
async function sendOutlook(env, chat, lang) {
  const { its } = await outlookItems(env, lang);
  if (!its.length) return tg(env, 'sendMessage', { chat_id: chat, text: T[lang].none });
  return tg(env, 'sendMessage', { chat_id: chat, text: `🇺🇿 <b>${OLK[lang]}</b>\n${(OLA[lang] || OLA.ru).pick}`, parse_mode: 'HTML', reply_markup: outlookKb(its, lang) });
}
// one period (key) or all of them: every map is its own photo with its own caption; the segment buttons go under the last one
async function sendOutlookPart(env, chat, lang, key) {
  const quiet = chat < 0;  // a group or channel: just the maps
  const { I, its } = await outlookItems(env, lang);
  if (!its.length) return tg(env, 'sendMessage', { chat_id: chat, text: T[lang].none });
  const v = encodeURIComponent(I.made || ''), list = key ? its.filter(i => i.key === key) : its;
  if (!list.length) return sendOutlook(env, chat, lang);
  const shots = [];
  for (const i of list) {
    const imgs = i.imgs || [i.img], caps = i.caps || [];
    imgs.forEach((im, k) => shots.push({ im, cap: `<b>${esc(i.title)}</b>${caps[k] ? ` · ${esc(caps[k])}` : ''}\n${ddm(i.start)}–${ddm(i.end)}${k === 0 && i.text ? `\n${esc(i.text)}` : ''}` }));
  }
  let r = null;
  for (let n = 0; n < shots.length; n++) {
    await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
    r = await tg(env, 'sendPhoto', { chat_id: chat, photo: `${base(env)}/prob/${shots[n].im}?v=${v}`, caption: shots[n].cap.slice(0, 1024), parse_mode: 'HTML',
      ...(n === shots.length - 1 && !quiet ? { reply_markup: outlookKb(its, lang, key) } : {}) });
  }
  return r;
}
/* ---------- the weather by regions and districts (Uzbekistan, Kazakhstan, Kyrgyzstan; prob/admin_wx.py) ---------- */
const ADM = new Set(['UZ', 'KZ', 'KG']);
const RGX = {
  ru: { btn: '🗺 Погода по регионам и районам', detail: 'Нажмите район — пришлю подробный прогноз: по часам и на 15 дней.', title: 'Погода по регионам', pick: 'Нажмите регион — покажу погоду по его районам:', today: 'сегодня', tomorrow: 'завтра', none: 'Погода по регионам ещё готовится, попробуйте чуть позже.', back: '⬅️ Все регионы', dists: 'по районам', foot: 'Температура: ночь…день. ☂ — вероятность дождя, ❄ — снега, ☀ — без осадков.' },
  uz: { btn: '🗺 Viloyat va tumanlar bo‘yicha', detail: 'Tumanni bosing — batafsil prognoz yuboraman: soatma-soat va 15 kunga.', title: 'Viloyatlar bo‘yicha ob-havo', pick: 'Viloyatni bosing — tumanlari bo‘yicha ob-havoni ko‘rsataman:', today: 'bugun', tomorrow: 'ertaga', none: 'Viloyatlar bo‘yicha ma’lumot tayyorlanmoqda, birozdan keyin urinib ko‘ring.', back: '⬅️ Barcha viloyatlar', dists: 'tumanlar bo‘yicha', foot: 'Harorat: tun…kun. ☂ — yomg‘ir ehtimoli, ❄ — qor, ☀ — yog‘insiz.' },
  en: { btn: '🗺 By regions and districts', detail: 'Tap a district — I will send the detailed forecast: by the hour and for 15 days.', title: 'Weather by regions', pick: 'Tap a region — I will show the weather in its districts:', today: 'today', tomorrow: 'tomorrow', none: 'The regions’ data is being prepared, try again a little later.', back: '⬅️ All regions', dists: 'by districts', foot: 'Temperature: night…day. ☂ — chance of rain, ❄ — snow, ☀ — dry.' } };
const t0 = v => v == null ? '—' : `${v > 0.5 ? '+' : ''}${Math.round(v)}°`.replace('+0°', '0°').replace('-0°', '0°').replace('-', '−');
const admLine = v => !v ? '—' : `${t0(v[0])}…${t0(v[1])} ${v[2] >= 20 ? `${v[3] ? '❄' : '☂'}${v[2]}%` : '☀'}`;
const admName = (a, lang) => (a.name[lang] || a.name.ru);
// a neat table in a fixed-width font: the name, today's night…day °C and precipitation, tomorrow's
const TBH = { ru: ['Регион', 'Сегодня', 'Завтра', 'Район'], uz: ['Hudud', 'Bugun', 'Ertaga', 'Tuman'], en: ['Region', 'Today', 'Tomorrow', 'District'] };
const TBF = { ru: 'Температура: ночь…день, °C · ☂️ вероятность дождя · ❄️ снег · — без осадков', uz: 'Harorat: tun…kun, °C · ☂️ yomg‘ir ehtimoli · ❄️ qor · — yog‘insiz', en: 'Temperature: night…day, °C · ☂️ chance of rain · ❄️ snow · — dry' };
const admCell = v => { if (!v) return ['—', '']; const t = `${t0(v[0])}…${t0(v[1])}`.replace(/°/g, ''); return [t, v[2] >= 20 ? `${v[3] ? '❄' : '☂'}${v[2]}%` : '—']; };
function admTable(rows, lang, first) {
  const H = TBH[lang] || TBH.ru, short = n => n.replace(/ viloyati$| обл\.$| области$| tumani$| р-н$| region$| district$/, '');
  let nm = rows.map(r => short(r.name)); nm = nm.map((x, i) => nm.some((y, j) => j !== i && (y === x || y.startsWith(x + ' '))) ? rows[i].name.replace(/ viloyati$/, ' vil.').replace(/ области$| обл\.$/, ' обл.') : x);
  const w = Math.min(17, Math.max(...nm.map(x => x.length), 6));
  const cut = x => x.length > w ? x.slice(0, w - 1) + '…' : x.padEnd(w);
  const line = (n, a, b) => `${cut(n)} ${a[0].padStart(7)} ${a[1].padEnd(5)} ${b[0].padStart(7)} ${b[1]}`;
  const head = `${(first || H[0]).padEnd(w)} ${H[1].padStart(7)}       ${H[2].padStart(7)}`;
  return qTbl([head, '─'.repeat(w + 30), ...rows.map((r, i) => line(nm[i], admCell(r.v[0]), admCell(r.v[1])))]);
}
// the same table for the temperature map: the name, today's and tomorrow's night…day °C (a quote, as the regions' table)
const TBT = { ru: 'Температура: ночь…день, °C', uz: 'Harorat: tun…kun, °C', en: 'Temperature: night…day, °C' };
function admTableT(rows, lang) {
  const H = TBH[lang] || TBH.ru, short = n => n.replace(/ viloyati$| обл\.$| области$| tumani$| р-н$| region$| district$/, '');
  let nm = rows.map(r => short(r.name)); nm = nm.map((x, i) => nm.some((y, j) => j !== i && (y === x || y.startsWith(x + ' '))) ? rows[i].name.replace(/ viloyati$/, ' vil.').replace(/ области$| обл\.$/, ' обл.') : x);
  const w = Math.min(17, Math.max(...nm.map(x => x.length), 6)), cut = x => x.length > w ? x.slice(0, w - 1) + '…' : x.padEnd(w), c = v => v ? `${t0(v[0])}…${t0(v[1])}`.replace(/°/g, '') : '—';
  return qTbl([`${H[0].padEnd(w)} ${H[1].padStart(9)} ${H[2].padStart(9)}`, '─'.repeat(w + 20), ...rows.map((r, i) => `${cut(nm[i])} ${c(r.v[0]).padStart(9)} ${c(r.v[1]).padStart(9)}`)]);
}
// the source file puts six districts of Tashkent city under the Tashkent region: they go back to the city (by their names; the indexes stay, so every district keeps its forecast)
const TCITYD = new Set(['Бектемир р-н', 'Сергели р-н', 'Чиланзар р-н', 'Учтепа р-н', 'Яшнобод р-н', 'Мирабад р-н']);
async function adminData(env, rid) {
  const A = await fetch(`${base(env)}/prob/hr/${rid}_admin.json?v=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (A && rid === 'UZ' && Array.isArray(A.adm1) && Array.isArray(A.adm2)) { const c = A.adm1.find(a => a.name && a.name.ru === 'Ташкент'); if (c) A.adm2 = A.adm2.map(d => d.name && TCITYD.has(d.name.ru) ? { ...d, p: c.id } : d); }
  return A;
}
// Uzbekistan's regions by zones (Valley / Tashkent and the north / Centre / South / West): one button per zone, the regions of a zone open under it
const ZONES = [['c', '🏙', { uz: 'Markaz (Toshkent)', ru: 'Центр (Ташкент)', en: 'Centre (Tashkent)' }], ['v', '🌄', { uz: 'Vodiy', ru: 'Долина', en: 'Valley' }], ['z', '🏛', { uz: 'Zarafshon', ru: 'Самарканд · Бухара · Навои', en: 'Samarkand · Bukhara · Navoi' }], ['s', '☀️', { uz: 'Janub', ru: 'Юг', en: 'South' }], ['w', '🌊', { uz: 'Shimoli-g‘arb', ru: 'Северо-запад', en: 'North-west' }]];
const zoneOf = a => { const e = String((a.name && a.name.en) || '').toLowerCase(); return /tashkent|syrdarya|sirdary|jizzakh|jizzax/.test(e) ? 'c' : /andijan|namangan|fergana/.test(e) ? 'v' : /samarkand|bukhara|navoi|navoiy/.test(e) ? 'z' : /kashkadarya|qashqadaryo|surkhandarya|surxondaryo/.test(e) ? 's' : 'w'; };
const NAVX = { uz: { back: '⬅️ Orqaga', home: '🏠 Bosh menyu' }, ru: { back: '⬅️ Назад', home: '🏠 Главное меню' }, en: { back: '⬅️ Back', home: '🏠 Main menu' } };
// the regions in the official order of their codes (01 Tashkent city, 10 Tashkent region, 20 Syrdarya … 95 Karakalpakstan), whatever the language
const REG_ORDER = [/tashkent city|toshkent shahri|г\. ?ташкент|^tashkent$|^toshkent$|^ташкент$/, /tashkent|toshkent|ташкент/, /syrdarya|sirdaryo|sirdarya|сырдар/, /jizza|джизак/, /samar|самарканд/, /fergana|farg|ферган/, /namangan|наманган/, /andij|андижан/, /kashka|qashqa|кашкадар/, /surkh|surxon|сурхандар/, /bukh|buxor|бухар/, /navo|навои|навоий/, /khorez|xorazm|хорезм/, /karakalp|qoraqalp|каракалп/];
const regRank = (...names) => { const ns = names.filter(Boolean).map(x => String(x).toLowerCase().trim()); const i = REG_ORDER.findIndex(re => ns.some(n => re.test(n))); return i < 0 ? 99 : i; };
const regCmp = (x, y) => regRank(admName(x, 'en'), admName(x, 'ru'), admName(x, 'uz')) - regRank(admName(y, 'en'), admName(y, 'ru'), admName(y, 'uz'));
const regShort = (a, lang) => /^(Toshkent|Ташкент|Tashkent)$/.test(admName(a, lang)) ? { uz: 'Toshkent shahri', ru: 'г. Ташкент', en: 'Tashkent city' }[lang] || admName(a, lang)
  : /^(Toshkent viloyati|Ташкентская обл\.|Tashkent Region)$/.test(admName(a, lang)) ? admName(a, lang) : admName(a, lang).replace(/ Respublikasi$|^Республика |^Republic of /, '').replace(/ обл\.$| области$| viloyati$| region$| Region$/, '');
// the regions' keyboard: the road button (Uzbekistan), the regions two in a row (a long name alone), `extra` rows, and the last row «Back · Main menu». ✅ marks the region `cur`. It only opens the list of districts: it never touches the saved/confirmed place.
function regionsKb(A, lang, rid, cur, zone, extra = []) {
  const N = NAVX[lang] || NAVX.ru, sorted = [...A.adm1].sort((x, y) => (regRank(admName(x, 'en'), admName(x, 'ru'), admName(x, 'uz')) - regRank(admName(y, 'en'), admName(y, 'ru'), admName(y, 'uz'))) || regShort(x, lang).localeCompare(regShort(y, lang)));
  const btn = a => ({ text: `${String(cur) === String(a.id) ? '✅ ' : ''}${regShort(a, lang)}`, callback_data: `RD:${lang}:${rid}:${a.id}` });
  const rows = []; if (rid === 'UZ') rows.push([{ text: (ROADX[lang] || ROADX.ru).btn, callback_data: `RR:${lang}:UZ`, style: 'success' }]);
  const LONG = 15; let pend = null;
  for (const a of sorted) {
    const b = btn(a);
    if (pend) { rows.push([pend, b]); pend = null; } else pend = b;
  }
  if (pend) rows.push([pend]);
  rows.push(...extra, [{ text: N.back, callback_data: `RK:${lang}:${rid}` }, { text: N.home, callback_data: `HM:${lang}` }]);
  return { inline_keyboard: rows, pairs: 'rd' };
}
// 🚗 the weather on the roads of Tashkent in the rush hours (07–10 and 16–21), 1–10, by district (prob/admin_wx.py road_index; ECMWF); not the traffic itself
const ROADX = {
  ru: { btn: '🚗 Дороги Ташкента в час пик', title: 'Погода на дорогах Ташкента в час пик', am: 'Утро 07–10', pm: 'Вечер 16–21', d: ['Сегодня', 'Завтра'], none: 'Данных пока нет, попробуйте позже.', foot: 'Индекс 1–10 — влияние погоды на дорогу (осадки, гололёд, ветер), а не сами пробки. Данные ECMWF.', why: { snow: 'снег', rain: 'дождь', ice: 'гололёд', wind: 'ветер', ok: 'без помех' }, worst: 'Сложнее всего' },
  uz: { btn: '🚗 Toshkent yo‘llari, tig‘iz soatlar', title: 'Toshkent yo‘llarida ob-havo, tig‘iz soatlar', am: 'Ertalab 07–10', pm: 'Kechqurun 16–21', d: ['Bugun', 'Ertaga'], none: 'Hozircha ma’lumot yo‘q, keyinroq urinib ko‘ring.', foot: '1–10 indeks — ob-havoning yo‘lga ta’siri (yog‘in, muzlama, shamol), tirbandlikning o‘zi emas. ECMWF ma’lumoti.', why: { snow: 'qor', rain: 'yomg‘ir', ice: 'muzlama', wind: 'shamol', ok: 'xalaqitsiz' }, worst: 'Eng qiyin' },
  en: { btn: '🚗 Tashkent roads at rush hour', title: 'Weather on Tashkent roads at rush hour', am: 'Morning 07–10', pm: 'Evening 16–21', d: ['Today', 'Tomorrow'], none: 'No data yet, try again later.', foot: 'The 1–10 index is the weather\'s effect on the road (precipitation, ice, wind), not the traffic itself. ECMWF data.', why: { snow: 'snow', rain: 'rain', ice: 'ice', wind: 'wind', ok: 'no trouble' }, worst: 'Hardest' },
};
async function sendRoad(env, chat, lang) {
  const X = ROADX[lang] || ROADX.ru, L2 = lang === 'uz' ? 'uz' : 'ru', A = await adminData(env, 'UZ');
  if (!A || !A.road || !A.road.length) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const why = e => !e ? '—' : e[3] ? X.why.ice : e[2] && e[1] >= 30 ? X.why.snow : e[1] >= 30 ? X.why.rain : e[4] >= 8 ? X.why.wind : X.why.ok;
  const bar = n => '█'.repeat(Math.round(n / 2)).padEnd(5, '░');
  const out = [`🚗 <b>${X.title}</b>`];
  for (let d = 0; d < 2; d++) {
    out.push('', `<b>${X.d[d]}</b>`);
    for (const [pi, lbl] of [[0, X.am], [1, X.pm]]) {
      const rows = A.road.map(r => ({ n: (r.name[L2] || r.name.ru).replace(/ р-н$| tumani$/, ''), e: r.v[d] && r.v[d][pi] })).filter(r => r.e).sort((a, b) => b.e[0] - a.e[0]);
      if (!rows.length) continue;
      const top = rows.slice(0, 4).map(r => `${r.n} ${r.e[0]}/10 (${why(r.e)})`).join(' · '), all = A.road_all && A.road_all.v[d] && A.road_all.v[d][pi];
      out.push(`${lbl}${all ? ` — ${bar(all[0])} <b>${all[0]}/10</b>, ${why(all)}, ${t0(all[5])}` : ''}`);
      if (rows[0].e[0] > 1) out.push(`   ${X.worst}: ${esc(top)}`);
    }
  }
  out.push('', `<i>${X.foot}</i>`);
  return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n').slice(0, 4000), parse_mode: 'HTML' });
}
// the two maps (today, tomorrow), then every region in a line with buttons that open its districts
// the regions' weather: ONE publication = one picture + one caption under it (the title, the table as a quote, the legend, the hint, the notice as a quote, the two links at the very end; sig() puts the notice and the links in order)
// the caption is cut down step by step to fit Telegram's 1024: first the title and the ruled line go, then the short notice is used
function regionsCaption(A, lang, rid) {
  const X = RGX[lang] || RGX.ru, rows = [...A.adm1].sort(regCmp).map(a => ({ name: admName(a, lang), v: a.v }));
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', hint = `📍 ${X.pick.replace(/:\s*$/, '.')}`;
  for (const [title, rule] of [[1, 1], [0, 1], [0, 0]]) {
    let tb = admTable(rows, lang); if (!rule) tb = tb.replace(/<code>─+<\/code>\n/, '');
    const body = [title ? `${FLAG[rid]} <b>${NAMES[rid][lang]} · ${X.title}</b>\n` : '', tb, '', TBF[L], '', hint].join('\n').replace(/^\n/, '').replace(/\n{3,}/g, '\n\n');
    const out = sig(body, 1024, L, true); if ((out.replace(/<[^>]+>/g, '').length <= 1024 && out.includes('ℹ️')) || (!title && !rule)) return out;
  }
}
const regPhotoT = (env, A, lang, rid, k = 0) => `${base(env)}/prob/hr/${rid}_admt_${lang === 'en' ? 'ru' : lang}_${k}.png?v=${encodeURIComponent(A.run) + '-t1'}`;
function regionsCaptionT(A, lang, rid) {
  const X = RGX[lang] || RGX.ru, L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', rows = [...A.adm1].sort(regCmp).map(a => ({ name: admName(a, lang), v: a.v }));
  const body = [`${FLAG[rid]} <b>${NAMES[rid][lang]} · ${(TTL[lang] || TTL.ru)}</b>\n`, admTableT(rows, lang), '', `<i>${TBT[L]}</i>`].join('\n');
  return sig(body, 1024, L, true);
}
const TTL = { ru: 'Температура по регионам', uz: 'Viloyatlar bo‘yicha harorat', en: 'Temperature by regions' };
const TBTN = { ru: '🌡 Карта температуры', uz: '🌡 Harorat xaritasi', en: '🌡 Temperature map' };
const regPhoto = (env, A, lang, rid, k = 0) => `${base(env)}/prob/hr/${rid}_adm_${lang === 'en' ? 'ru' : lang}_${k}.png?v=${encodeURIComponent(A.run) + '-r4'}`;  // r4 (fill by district): the picture's own version (a new design is a new address, or Telegram shows the old one from its cache)
async function sendRegions(env, chat, lang, rid) {
  const X = RGX[lang] || RGX.ru, A = await adminData(env, rid);
  if (!A) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
  const kb = regionsKb(A, lang, rid, undefined, undefined, [[{ text: ({ ru: '🗺 Карта на завтра', uz: '🗺 Ertangi xarita', en: '🗺 Tomorrow’s map' })[lang] || '🗺 Карта на завтра', callback_data: `AX:${lang}:${rid}` }], [{ text: TBTN[lang] || TBTN.ru, callback_data: `AT:${lang}:${rid}` }]]);
  return tg(env, 'sendPhoto', { chat_id: chat, photo: regPhoto(env, A, lang, rid), caption: regionsCaption(A, lang, rid), parse_mode: 'HTML', reply_markup: kb });
}
function regionsList(A, lang, rid, chat, cur) {
  const X = RGX[lang] || RGX.ru, rows = [...A.adm1].sort(regCmp).map(a => ({ name: admName(a, lang), v: a.v }));
  return { chat_id: chat, text: [`${FLAG[rid]} <b>${NAMES[rid][lang]} · ${X.title}</b>`, admTable(rows, lang), `<i>${TBF[lang] || TBF.ru}</i>`, '', X.pick].join('\n').slice(0, 4000), parse_mode: 'HTML', reply_markup: regionsKb(A, lang, rid, cur) };
}
// one region: its districts, today and tomorrow (the message changes in place when another region is pressed)
async function sendDistricts(env, chat, lang, rid, id, msgId, photo) {  // photo: the pressed message is the regions' picture (its caption is too short for the districts): a new message, no video
  const X = RGX[lang] || RGX.ru, A = await adminData(env, rid);
  if (!A) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const r = A.adm1.find(a => a.id === id); if (!r) return sendRegions(env, chat, lang, rid);
  if (false && !msgId && !photo) { const mv = await moist2Url(env, lang, rid, 0, id); if (mv) await tg(env, 'sendVideo', { chat_id: chat, video: mv, caption: `💧 ${esc(admName(r, lang))} · ${(TJX[lang] || TJX.ru).moist2}`, parse_mode: 'HTML', supports_streaming: true }); }
  const ds = A.adm2.map((d, i) => ({ ...d, i })).filter(d => d.p === id).sort((x, y) => admName(x, lang).localeCompare(admName(y, lang)));
  const text = [`🗺 <b>${esc(admName(r, lang))}</b> · ${X.dists}`, `${X.today}: ${admLine(r.v[0])} · ${X.tomorrow}: ${admLine(r.v[1])}`,
    admTable(ds.map(d => ({ name: admName(d, lang), v: d.v })), lang, (TBH[lang] || TBH.ru)[3]), `<i>${TBF[lang] || TBF.ru}</i>`, '', `<i>${X.detail}</i>`].join('\n').slice(0, 4000);
  // a button per district: its detailed forecast (by hours, 15 days) at the district's centre
  const btn = ds.map(d => ({ text: admName(d, lang).replace(/ р-н$| tumani$/, ''), callback_data: `RX:${lang}:${rid}:${d.i}` })), rows = [];
  for (let i = 0; i < btn.length; i += 3) rows.push(btn.slice(i, i + 3));
  const cc = r.c || (ds[0] && ds[0].c);  // the region's 15 days as a chart, at its centre
  const kb = { inline_keyboard: [...(rid === 'UZ' ? [[{ text: ({ ru: '🎞 Видео по районам', uz: '🎞 Tumanlar bo‘yicha video', en: '🎞 Video by district' })[lang] || '🎞', callback_data: `UR:${lang}:UZ:${id}` }]] : []), ...(cc ? [[{ ...phBtn(lang, +cc[1], +cc[0]), text: `${(PHX[lang] || PHX.ru).btn}: ${admName(r, lang)}` }]] : []), ...rows, [{ text: X.back, callback_data: `RB:${lang}:${rid}:${id}` }, { text: (NAVX[lang] || NAVX.ru).home, callback_data: `HM:${lang}` }]] };
  const body = { chat_id: chat, text, parse_mode: 'HTML', reply_markup: kb };
  if (msgId && !photo) { const e = await tg(env, 'editMessageText', { ...body, message_id: msgId }); if (e.ok || /not modified/.test(e.description || '')) return e; }
  return tg(env, 'sendMessage', body);
}

/* ---------- where the rain and snow come from (prob/trajectory.py: the air's path 2 days back) ---------- */
const TRJ = new Set(['UZ', 'KZ', 'KG']);
const TJX = { ru: { btn: '🧭 Откуда придут осадки', moist: 'Откуда идёт дождь, 3 дня: серое — тучи, синее — дождь, фиолетовое — снег, красное — циклон, жёлтое — сильный ветер, оранжевый пунктир — путь влаги к городу (ECMWF)', m15: '📅 Видео на 7 дней', acc: '💧 Сколько выпадет дождя и снега', accCap: 'Сколько выпадет: дождь (мм) и снег (см) нарастают с начала прогноза; у городов — сумма (ECMWF, 3 дня)', moist2: 'дождь, снег и ветер на 2 дня (область — в окне)', moist15: 'Дождь, снег и ветер на 7 дней (ECMWF)', m15none: 'Видео на 7 дней ещё готовится — загляните чуть позже.', title: 'Откуда придут осадки', none: 'В ближайшие 3 дня осадков в крупных городах не ожидается — показывать нечего. ☀️', foot: 'Линия — путь воздуха (на высоте ~3 км), который принесёт осадки, за 2 суток до их начала. Модель ECMWF.' },
              uz: { btn: '🧭 Yog‘in qayerdan keladi', moist: 'Yomg‘ir qayerdan keladi, 3 kun: kulrang — bulut, ko‘k — yomg‘ir, binafsha — qor, qizil — siklon, sariq — kuchli shamol, to‘q sariq punktir — namlikning shaharga yo‘li (ECMWF)', m15: '📅 7 kunlik video', acc: '💧 Qancha yomg‘ir va qor yog‘adi', accCap: 'Qancha yog‘adi: yomg‘ir (mm) va qor (sm) prognoz boshidan yig‘iladi; shaharlarda — jami (ECMWF, 3 kun)', moist2: 'yomg‘ir, qor va shamol 2 kunga (viloyat — oynada)', moist15: 'Yomg‘ir, qor va shamol 7 kunga (ECMWF)', m15none: '7 kunlik video hali tayyorlanmoqda — birozdan keyin qarang.', title: 'Yog‘in qayerdan keladi', none: 'Yaqin 3 kunda yirik shaharlarda yog‘in kutilmaydi — ko‘rsatadigan narsa yo‘q. ☀️', foot: 'Chiziq — yog‘in olib keladigan havoning (~3 km balandlikda) boshlanishidan 2 kun oldingi yo‘li. ECMWF modeli.' },
              en: { btn: '🧭 Where the rain comes from', moist: 'Where the rain comes from, 3 days: grey — clouds, blue — rain, violet — snow, red — cyclone, yellow — strong wind, orange dashes — the moisture’s path to a city (ECMWF)', m15: '📅 7-day video', acc: '💧 How much rain and snow will fall', accCap: 'How much will fall: rain (mm) and snow (cm) adding up from the start of the forecast; totals at the cities (ECMWF, 3 days)', moist2: 'Rain, snow and wind for 2 days (the region in a window)', moist15: 'Rain, snow and wind for 7 days (ECMWF)', m15none: 'The 7-day video is still being prepared — check a little later.', title: 'Where the rain comes from', none: 'No precipitation expected in the big cities in the next 3 days. ☀️', foot: 'The line — the 2-day path of the air (at ~3 km) that brings the precipitation, before it starts. ECMWF model.' } };
async function trajData(env, rid) { return fetch(`${base(env)}/prob/hr/${rid}_traj.json?v=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null); }
/* ---------- 🎬 all the videos in one place, in the one look (tools/prob15_video.py, moist15_video.py, weeks_video.py, place15.py) ---------- */
const VHX = { ru: { temp: '🌡 Температура воздуха · 15 дней по часам', tcap: 'Температура воздуха · 15 дней по часам · изотермы, ветер', cap: 'Вероятность осадков и температура · 15 дней по часам · тучи, туман, гроза', moist: '🧭 Откуда идёт влага · тучи и осадки · 7 дней', weeks: '📅 По неделям: осадки к норме и температура', sat: '🛰 Спутник: чёткие снимки дня и облака до текущего часа', place: '📍 Моё место крупно + страна' },
  uz: { temp: '🌡 Havo harorati · 15 kun soatma-soat', tcap: 'Havo harorati · 15 kun soatma-soat · izotermalar, shamol', cap: 'Yog‘ingarchilik ehtimoli va harorat · 15 kun soatma-soat · bulut, tuman, momaqaldiroq', moist: '🧭 Namlik qayerdan keladi · bulut va yog‘in · 7 kun', weeks: '📅 Haftalar bo‘yicha: yog‘in me’yorga va harorat', sat: '🛰 Sun’iy yo‘ldosh: kunning aniq suratlari va hozirgacha bulutlar', place: '📍 Mening joyim yaqindan + davlat' },
  en: { temp: '🌡 Air temperature · 15 days by the hour', tcap: 'Air temperature · 15 days by the hour · isotherms, wind', cap: 'Chance of precipitation and temperature · 15 days by the hour · clouds, fog, thunder', moist: '🧭 Where the moisture comes from · clouds and rain · 7 days', weeks: '📅 By weeks: precipitation against the normal and temperature', sat: '🛰 Satellite: sharp passes of the day and clouds up to now', place: '📍 My place close up + the country' } };
const P15B = { '': '', _t: '-t', _c: '-cl' };  // each kind of video is built by its own job, on its own branch
const p15url = (rid, L, t = '') => rid === 'UZ' ? `${EVRAW}/p15${P15B[t]}/p15${t}_${L}.mp4` : `${EVRAW}/p15c-${rid}${P15B[t]}/country_${rid}${t}_${L}.mp4`;
const p15old = (rid, L, t = '') => rid === 'UZ' ? `${EVRAW}/p15/p15${t}_${L}.mp4` : `${EVRAW}/p15c-${rid}/country_${rid}${t}_${L}.mp4`;  // before the kinds had their own branches
const head = u => fetch(u, { method: 'HEAD' }).then(r => r.ok).catch(() => false);
async function vidUrl(rid, L, t = '') { const a = p15url(rid, L, t); if (await head(a)) return a; const b = p15old(rid, L, t); return (await head(b)) ? b : null; }
const VMX = { ru: { h: '🌤 <b>Прогноз</b> — что показать?', prob: '🌧 Осадки · 15 дней', temp: '🌡 Температура · 15 дней', cloud: '☁️ Тучи и грозы · 15 дней', moist: '🧭 Откуда идёт влага', weeks: '📅 По неделям', sat: '🛰 Спутник сейчас', air: '🌫 Воздух · 24 часа', risk: '⚠️ Опасная погода · 15 дней', place: '📍 Моё место крупно', ccap: 'Тучи и грозы · 15 дней по часам · ветер' },
  uz: { h: '🌤 <b>Prognoz</b> — nimani ko‘rsatay?', prob: '🌧 Yog‘in · 15 kun', temp: '🌡 Harorat · 15 kun', cloud: '☁️ Bulut va momaqaldiroq · 15 kun', moist: '🧭 Namlik qayerdan', weeks: '📅 Haftalar bo‘yicha', sat: '🛰 Sun’iy yo‘ldosh', air: '🌫 Havo · 24 soat', risk: '⚠️ Xavfli ob-havo · 15 kun', place: '📍 Joyim yaqindan', ccap: 'Bulut va momaqaldiroq · 15 kun soatma-soat · shamol' },
  en: { h: '🌤 <b>Forecast</b> — what shall I show?', prob: '🌧 Precipitation · 15 days', temp: '🌡 Temperature · 15 days', cloud: '☁️ Clouds · 15 days', moist: '🧭 Where moisture comes from', weeks: '📅 By weeks', sat: '🛰 Satellite now', air: '🌫 Air · 24 hours', risk: '⚠️ Dangerous weather · 15 days', place: '📍 My place close up', ccap: 'Clouds and thunderstorms · 15 days by the hour · wind' } };
function fogTexts(F) {  // the channel's fog text: the situation over Uzbekistan in uz / ru / en, then every region and district ONCE (names uz · ru)
  const R = (F && F.regions) || [], hm = t => String(t).slice(11, 16), all = R.flatMap(r => r.districts.map(d => ({ d, r })));
  if (!all.length) return null;
  const sh = F.share || [], hs = F.hours || [], mx = Math.max(0, ...sh), pk = sh.indexOf(mx), on = sh.map((x, i) => x >= Math.max(0.05, mx * 0.3) ? i : -1).filter(i => i >= 0);
  const a = on.length ? hm(hs[on[0]]) : hm(all.map(x => x.d.frm).sort()[0]), b = on.length ? hm(hs[Math.min(on[on.length - 1] + 1, hs.length - 1)]) : hm(all.map(x => x.d.to).sort().slice(-1)[0]), p = pk >= 0 && hs[pk] ? hm(hs[pk]) : hm(all[0].d.peak || all[0].d.frm);
  const top = [...R].sort((x, y) => y.districts.length - x.districts.length).slice(0, 3), vmin = Math.min(...all.map(x => x.d.vis || 9999)), n = all.length, hi = all.filter(x => (x.d.prob || 0) >= 60).length;
  const nm = (r, L) => L === 'en' ? r.uz.replace(/ viloyati$/, ' Region').replace(/ shahri$/, ' city') : r[L];
  const head = {
    uz: `🌫 <b>Tuman · keyingi 24 soat</b>\nO‘zbekistonda ${n} ta tumanda tuman ehtimoli bor${hi ? `, ulardan ${hi} tasida — yuqori (60% va undan ko‘p)` : ''}. Eng ko‘p — ${top.map(r => nm(r, 'uz')).join(', ')}. Asosiy davr ${a}–${b}, eng kuchli payti ${p} atrofida; ko‘rinish ${vmin} m gacha pasayishi mumkin.`,
    ru: `🌫 <b>Туман · ближайшие 24 часа</b>\nВероятность тумана есть в ${n} районах Узбекистана${hi ? `, в ${hi} из них высокая (60% и больше)` : ''}. Больше всего — ${top.map(r => nm(r, 'ru')).join(', ')}. Основной период ${a}–${b}, сильнее всего около ${p}; видимость может снижаться до ${vmin} м.`,
    en: `🌫 <b>Fog · next 24 hours</b>\nFog is possible in ${n} districts of Uzbekistan${hi ? `, likely (60% or more) in ${hi}` : ''}. Most of it in ${top.map(r => nm(r, 'en')).join(', ')}. Main period ${a}–${b}, densest around ${p}; visibility may drop to ${vmin} m.` };
  const legend = '<i>ehtimol · вероятность · probability — ko‘rinish · видимость · visibility — boshlanishi → kuchayishi → tarqalishi · начало → усиление → рассеивание · onset → peak → clearing</i>';
  const blocks = R.map(r => `<b>${esc(r.uz.replace(/ viloyati$/, ' vil.'))} · ${esc(r.ru)}</b>\n` + r.districts.map(d => `• ${esc(d.uz.replace(/ tumani$/, ''))} · ${esc(d.ru.replace(/ р-н$/, ''))} — ${d.prob != null ? d.prob + '%' : '—'} · ≤${d.vis} m · ${hm(d.frm)} → ${hm(d.peak || d.frm)} → ${hm(d.to)}`).join('\n'));
  return { head: [head.uz, head.ru, head.en].join('\n\n'), legend, blocks };
}
function fogCaption(F, L = 'uz') {  // the channel: everything under the video, short — the period, the worst visibility, then by region: in which districts there is fog (one language)
  const R = (F && F.regions) || [], hm = t => String(t).slice(11, 16), all = R.flatMap(r => r.districts);
  if (!all.length) return null;
  const ru = L === 'ru', sh = F.share || [], hs = F.hours || [], mx = Math.max(0, ...sh), pk = sh.indexOf(mx), on = sh.map((x, i) => x >= Math.max(0.05, mx * 0.3) ? i : -1).filter(i => i >= 0);
  const a = on.length ? hm(hs[on[0]]) : hm(all.map(d => d.frm).sort()[0]), b = on.length ? hm(hs[Math.min(on[on.length - 1] + 1, hs.length - 1)]) : hm(all.map(d => d.to).sort().slice(-1)[0]);
  const p = pk >= 0 && hs[pk] ? hm(hs[pk]) : a, vmin = Math.min(...all.map(d => d.vis || 9999));
  const rn = r => ru ? String(r.ru || r.uz).replace(/^Ташкент$/, 'г. Ташкент') : r.uz.replace(/^Toshkent viloyati$/, 'Toshkent vil.').replace(/ viloyati$/, '').replace(/ Respublikasi$/, '').replace(/^Toshkent shahri$/, 'Toshkent sh.');
  const dn = d => ru ? String(d.ru || d.uz).replace(/ р-н$/, '') : d.uz.replace(/ tumani$/, '').replace(/ shahri$/, ' sh.');
  const regs = [...R].sort((x, y) => y.districts.length - x.districts.length || Math.max(...y.districts.map(d => d.prob || 0)) - Math.max(...x.districts.map(d => d.prob || 0)));
  const head = ru ? `🌫 <b>Туман</b> — ${a}–${b}\n🕓 гуще всего ~${p} · 👁 до ${vmin} м\n` : `🌫 <b>Tuman</b> — ${a}–${b}\n🕓 eng quyuq ~${p} · 👁 ${vmin} m gacha\n`;
  const tail = ru ? `\n<i>Всего в ${all.length} районах; жирным — вероятность от 60%</i>` : `\n<i>Jami ${all.length} ta tumanda; qalin — ehtimol 60% va undan yuqori</i>`;
  const line = (r, k) => { const ds = [...r.districts].sort((x, y) => (y.prob || 0) - (x.prob || 0)), sh_ = ds.slice(0, k).map(d => (d.prob || 0) >= 60 ? `<b>${esc(dn(d))}</b>` : esc(dn(d)));
    return `📍 <b>${esc(rn(r))}</b> (${ds.length}): ${sh_.join(', ')}${ds.length > k ? ` +${ds.length - k}` : ''}`; };
  const vis = t => t.replace(/<[^>]+>/g, '').length;
  for (const k of [8, 6, 4, 3, 2]) {  // as many names per region as fit in one caption
    const lines = regs.map(r => line(r, k)); let body = lines.join('\n'), cut = 0;
    while (vis(head + body + tail) > 960 && lines.length > 1) { lines.pop(); cut++; body = lines.join('\n') + (ru ? `\n… ещё ${cut} обл.` : `\n… +${cut} viloyat`); }
    if (vis(head + body + tail) <= 960 && (cut === 0 || k === 2)) return head + '\n' + body + tail;
  }
  return head + tail;
}
async function fogChan(env, F, video) {  // the channel: ONE post — the video with the short fog text under it (Uzbek); Russian and English behind the buttons
  const cap = fogCaption(F, 'uz'); if (!cap) return null;
  const T = fogTexts(F); await langKeep(env, 'fog', 'ru', fogCaption(F, 'ru'), [String(video).replace('_uz.mp4', '_ru.mp4')]);
  if (T) await langKeep(env, 'fog', 'en', [T.head.split('\n\n')[2] || '', '', ...T.blocks.map(b => b.replace(/ · [^<\n]*<\/b>/, '</b>'))].join('\n').slice(0, 3900));
  const v = await tg(env, 'sendVideo', { chat_id: CHAN, video, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML', nosig: true, caption: cap, reply_markup: chanKb('fog') });
  if (v.ok) await setKv(env, `chan_fog_ids_${todayTZ()}`, JSON.stringify([v.result.message_id])); return v;
}
async function fogRedo(env) {  // once (07.12.2026): tonight's fog post (old data, old text) is removed and posted again from a fresh mixed forecast
  if (await kv(env, 'fog_redo_1207')) return;
  const F = await fetch(`${EVRAW}/fog/fog.json?v=${Math.floor(Date.now() / 300e3)}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!F || F.method !== 'mix-ecmwf-ens+best' || Date.parse(F.made) < Date.parse('2026-12-07T17:30:00Z')) return;  // wait for the fresh mixed run
  await setKv(env, 'fog_redo_1207', 'run'); const admin = await kv(env, 'admin');
  const m = await tg(env, 'sendMessage', { chat_id: CHAN, text: '.', disable_notification: true, nosig: true }); if (!m.ok) return; const N = m.result.message_id; await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: N });
  const del = [];
  for (let id = N - 1; id >= N - 8; id--) {
    const f = admin ? await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true }) : null; if (!f || !f.ok) continue;
    const x = f.result, cap = x.caption || x.text || ''; await tg(env, 'deleteMessage', { chat_id: admin, message_id: x.message_id });
    if (!/[Tt]uman|Туман|туман/.test(cap)) break; del.push(id);
  }
  for (const id of del) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id });
  const r = (F.regions || []).length ? await fogChan(env, F, `${EVRAW}/fog/fog24_uz.mp4?v=${Math.floor(Date.now() / 300e3)}`) : null;
  await setKv(env, 'fog_redo_1207', `deleted ${del.join(',')} posted ${r && r.ok ? 'yes' : 'no'}`);
}
function fogSummary(R, L) {  // the conclusion: where the fog is (regions, districts), from when to when, how many hours, the worst visibility
  const L2 = L === 'uz' ? 'uz' : 'ru', hm = t => String(t).slice(11, 16), hrs = d => Math.max(1, Math.round((Date.parse(d.to) - Date.parse(d.frm)) / 3600e3) + 1);
  const W = { ru: { h: '🌫 <b>Туман: где и надолго ли</b>', d: n => `${n} ${n % 10 === 1 && n % 100 !== 11 ? 'район' : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 'района' : 'районов'}`, hh: n => `${n} ч`, vis: 'видимость до', m: 'м',
      c: (top, avg, lg, end) => `<b>Вывод:</b> больше всего тумана — ${top}. В среднем туман держится около ${avg} ч; дольше всего — ${lg}. Рассеется к ${end}.` },
    uz: { h: '🌫 <b>Tuman: qayerda va qancha davom etadi</b>', d: n => `${n} ta tuman`, hh: n => `${n} soat`, vis: 'ko‘rinish', m: 'm gacha',
      c: (top, avg, lg, end) => `<b>Xulosa:</b> tuman eng ko‘p — ${top}. O‘rtacha ${avg} soat davom etadi; eng uzoq — ${lg}. ${end} ga borib tarqaladi.` } }[L2];
  const rows = R.map(r => { const ds = r.districts || []; if (!ds.length) return null; const f = ds.map(d => d.frm).sort()[0], t = ds.map(d => d.to).sort().slice(-1)[0], hs = ds.map(hrs).sort((a, b) => a - b), med = hs[Math.floor(hs.length / 2)], vs = ds.map(d => d.vis).filter(v => v != null);
    return { r, n: ds.length, f, t, med, vmin: vs.length ? Math.max(50, Math.round(Math.min(...vs) / 50) * 50) : null }; }).filter(Boolean).sort((a, b) => b.n - a.n);
  if (!rows.length) return '';
  const all = R.flatMap(r => (r.districts || []).map(d => ({ d, r, h: hrs(d) }))), avg = Math.round(all.reduce((a, x) => a + x.h, 0) / all.length), lg = all.sort((a, b) => b.h - a.h)[0], end = rows.map(x => x.t).sort().slice(-1)[0];
  const lines = rows.slice(0, 8).map(x => `• <b>${esc(x.r[L2])}</b>: ${W.d(x.n)}, ${hm(x.f)}–${hm(x.t)} (${L2 === 'ru' ? 'обычно' : 'odatda'} ~${W.hh(x.med)})${x.vmin != null ? `, ${W.vis} ${x.vmin} ${W.m}` : ''}`);
  const top = rows.slice(0, 3).map(x => esc(x.r[L2])).join(', ').replace(/\.$/, '');
  return [W.h, ...lines, '', W.c(top, avg, `${esc(lg.d[L2])} (${esc(lg.r[L2])}), ${hm(lg.d.frm)}–${hm(lg.d.to)}, ${W.hh(lg.h)}`, hm(end))].join('\n');
}
async function sendFog(env, chat, lang, rid, quiet) {  // 🌫 fog in the next 24 hours: in Uzbekistan region by region, district by district (tools/fog_list.py, hourly); elsewhere at the person's place
  const X = { ru: { h: '🌫 <b>Туман в ближайшие сутки</b>', none: '🌫 В ближайшие сутки тумана не ожидается.', vis: 'видимость до {v} м', mine: '📍 У вас', src: 'Прогноз: ECMWF, ICON, GFS (Open-Meteo)', tip: '🚗 На дорогах будьте осторожны: включите ближний свет и держите дистанцию.' },
    uz: { h: '🌫 <b>Keyingi sutkada tuman</b>', none: '🌫 Keyingi sutkada tuman kutilmaydi.', vis: 'ko‘rinish {v} m gacha', mine: '📍 Sizda', src: 'Prognoz: ECMWF, ICON, GFS (Open-Meteo)', tip: '🚗 Yo‘lda ehtiyot bo‘ling: yaqin chiroqni yoqing va masofani saqlang.' },
    en: { h: '🌫 <b>Fog in the next 24 hours</b>', none: '🌫 No fog expected in the next 24 hours.', vis: 'visibility down to {v} m', mine: '📍 At your place', src: 'Forecast: ECMWF, ICON, GFS (Open-Meteo)', tip: '🚗 Drive carefully: dipped headlights and a longer distance.' } }[lang] || {};
  const u = chat > 0 ? await getUser(env, chat) : null, pl = u && u.place ? JSON.parse(u.place) : null, hm = t => String(t).slice(11, 16), L2 = lang === 'uz' ? 'uz' : 'ru';
  const span = d => `${hm(d.frm)}–${hm(d.to)}${d.vis != null ? ` · ${X.vis.replace('{v}', Math.max(50, Math.round(d.vis / 50) * 50))}` : ''}`;
  const inUz = rid === 'UZ' || (pl && +pl[1] > 55.9 && +pl[1] < 73.2 && +pl[0] > 37.1 && +pl[0] < 45.6);
  if (inUz) {
    const F = await fetch(`${EVRAW}/fog/fog.json?v=${Math.floor(Date.now() / 600e3)}`).then(r => r.ok ? r.json() : null).catch(() => null);
    const R = (F && F.regions) || [];
    if (!R.length) return quiet ? null : tg(env, 'sendMessage', { chat_id: chat, text: X.none });
    let mine = null;
    if (pl) for (const r of R) for (const d of r.districts) { const km = Math.hypot((d.lat - pl[0]) * 111, (d.lon - pl[1]) * 85); if (km < 30 && (!mine || km < mine.km)) mine = { ...d, km }; }
    const fv = `${EVRAW}/fog/fog24_${L2}.mp4`;
    if (await head(fv)) {  // the 24-hour fog video, with a short caption (your district, how many districts)
      const nD = R.reduce((a_, r) => a_ + r.districts.length, 0);
      await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
      if (chat === CHAN) return fogChan(env, F, `${fv}?v=${Math.floor(Date.now() / 1800e3)}`);
      return tg(env, 'sendVideo', { chat_id: chat, video: `${fv}?v=${Math.floor(Date.now() / 1800e3)}`, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML',
        caption: [X.h, mine ? `${X.mine}: <b>${esc(mine[L2])}</b> — ${span(mine)}` : '', `${{ ru: 'Районов в тумане', uz: 'Tumanli tumanlar', en: 'Districts with fog' }[lang]}: ${nD}`, X.tip].filter(Boolean).join('\n'),
        ...(chat > 0 ? { reply_markup: { inline_keyboard: [[notifBtn(lang, 'fog')]] } } : {}) });
    }
    const lines = [X.h, ''];
    if (mine) lines.push(`${X.mine}: <b>${esc(mine[L2])}</b> — ${span(mine)}`, '');
    for (const r of R) { lines.push(`<b>${esc(r[L2])}</b>`); for (const d of r.districts) lines.push(`  • ${esc(d[L2])} — ${span(d)}`); }
    lines.push('', X.tip, `<i>${X.src}</i>`);
    return tg(env, 'sendMessage', { chat_id: chat, text: lines.join('\n').slice(0, 4000), parse_mode: 'HTML', ...(chat > 0 ? { reply_markup: { inline_keyboard: [[notifBtn(lang, 'fog')]] } } : {}) });
  }
  if (!pl) return quiet ? null : tg(env, 'sendMessage', { chat_id: chat, text: T[lang].locAsk, reply_markup: locOnce(lang) });
  const j = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${(+pl[0]).toFixed(3)}&longitude=${(+pl[1]).toFixed(3)}&hourly=weather_code,visibility&forecast_hours=24&timezone=auto`).then(r => r.ok ? r.json() : null).catch(() => null);
  const h = j && j.hourly, k = h ? h.time.map((t, i) => i).filter(i => [45, 48].includes(h.weather_code[i]) || (h.visibility[i] != null && h.visibility[i] < 1000)) : [];
  if (!k.length) return quiet ? null : tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const np = await nearestPlace(env, +pl[0], +pl[1]), vis = Math.min(...k.map(i => h.visibility[i]).filter(v => v != null));
  return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', text: `${X.h}\n\n${X.mine}${np ? ` (${esc(pname(np, lang))})` : ''}: ${span({ frm: h.time[k[0]], to: h.time[k[k.length - 1]], vis: isFinite(vis) ? vis : null })}\n\n${X.tip}\n<i>${X.src}</i>` });
}
async function sendRisk(env, chat, lang, only) {  // ⚠️ the 15-day dangerous-weather video (tools/risk_video.py: ECMWF ensemble probabilities)
  const L = lang === 'uz' ? 'uz' : 'ru', url = `${EVRAW}/risk/risk_${L}.mp4`, X = VMX[lang] || VMX.ru;
  if (!(await fetch(url, { method: 'HEAD' }).then(r => r.ok).catch(() => false))) return only ? tg(env, 'sendMessage', { chat_id: chat, text: lang === 'uz' ? 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.' : lang === 'en' ? 'The video is being made, try again a little later.' : 'Видео готовится, попробуйте чуть позже.' }) : null;
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: `${url}?v=${Math.floor(Date.now() / 1800e3)}`, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML',
    caption: `${X.risk} · ${FLAG.UZ} <b>${NAMES.UZ[lang]}</b>\n${{ ru: 'Вероятности ансамбля ECMWF: ливни, снегопады, сильный ветер, грозы, мороз и жара', uz: 'ECMWF ansambl ehtimollari: jala, qor, kuchli shamol, momaqaldiroq, sovuq va jazirama', en: 'ECMWF ensemble probabilities: downpours, snowfall, strong wind, thunderstorms, frost and heat' }[lang]}` });
}
// the eight newer videos of Uzbekistan (tools/extra_videos.py → branch "extra"): buttons, sending, and the channel's schedule (notif secs x_<name>)
const MGC = [['tashkent', 'Toshkent', 'Ташкент'], ['nurafshon', 'Nurafshon', 'Нурафшон'], ['gulistan', 'Guliston', 'Гулистан'], ['jizzakh', 'Jizzax', 'Джизак'], ['samarkand', 'Samarqand', 'Самарканд'], ['fergana', 'Farg‘ona', 'Фергана'], ['namangan', 'Namangan', 'Наманган'],
  ['andijan', 'Andijon', 'Андижан'], ['karshi', 'Qarshi', 'Карши'], ['termez', 'Termiz', 'Термез'], ['bukhara', 'Buxoro', 'Бухара'], ['navoi', 'Navoiy', 'Навои'], ['urgench', 'Urganch', 'Ургенч'], ['nukus', 'Nukus', 'Нукус']];  // the city meteograms
const XVN = [];  // the newer videos are the channel's own (@osmon_obhavo): not in the bot's menu
const XVN_ALL = ['pass', 'frost', 'dust', 'models', 'short', 'week', 'snow', 'sky'];
const XVX = {
  ru: { pass: ['🏔 Горные дороги (Камчик)', 'Горные дороги на 3 дня по часам: снег, гололёд, туман, ветер · Камчик, Тахтакарача, дорога на Чимган'], frost: ['🥶 Заморозки на 7 ночей', 'Заморозки на 7 ночей: где ниже 0° — берегите сады и теплицы'],
    dust: ['🌪 Ветер и пыль', 'Ветер и пыль на 3 дня (CAMS)'], models: ['🧮 Модели спорят', 'Как 10 моделей мира видят Ташкент на 7 дней'], short: ['📱 Завтра по областям (вертикальное)', 'Завтра в 14 областях'],
    week: ['📊 Итоги недели', 'Итоги недели: осадки, самое тёплое и холодное место'], snow: ['❄️ Снег в горах', 'Снег в горах: неделю назад и сейчас, прогноз высоты снега'], sky: ['🌌 Ночное небо', 'Ночное небо: где ясно, закат, восход, Луна'],
    menu: '🆕 Новые видео', none: 'Это видео ещё готовится, попробуйте позже.' },
  uz: { pass: ['🏔 Tog‘ yo‘llari (Qamchiq)', 'Tog‘ yo‘llari 3 kun soatma-soat: qor, muz, tuman, shamol · Qamchiq, Taxtaqoracha, Chimyon yo‘li'], frost: ['🥶 Tungi sovuq · 7 kun', 'Tungi sovuq 7 kunga: 0° dan past joylar — bog‘lar va issiqxonalarni asrang'],
    dust: ['🌪 Shamol va chang', 'Shamol va chang 3 kunga (CAMS)'], models: ['🧮 Modellar bahslashmoqda', '10 ta jahon modeli Toshkentni 7 kunga qanday ko‘rmoqda'], short: ['📱 Ertaga viloyatlarda (vertikal)', 'Ertaga 14 viloyatda'],
    week: ['📊 Hafta yakuni', 'Hafta yakuni: yog‘in, eng issiq va eng sovuq joy'], snow: ['❄️ Tog‘lardagi qor', 'Tog‘lardagi qor: bir hafta oldin va hozir, qor qalinligi prognozi'], sky: ['🌌 Tungi osmon', 'Tungi osmon: qayer ochiq, quyosh botishi va chiqishi, Oy'],
    menu: '🆕 Yangi videolar', none: 'Bu video hali tayyorlanmoqda, keyinroq urinib ko‘ring.' } };
XVX.en = { pass: ['🏔 Mountain roads (Kamchik)', 'Mountain roads for 3 days by the hour: snow, ice, fog, wind · Kamchik, Takhtakaracha, the road to Chimgan'], frost: ['🥶 Frost: 7 nights', 'Frost for 7 nights: where it is below 0° — protect gardens and greenhouses'],
  dust: ['🌪 Wind and dust', 'Wind and dust for 3 days (CAMS)'], models: ['🧮 Models disagree', 'How 10 world models see Tashkent for 7 days'], short: ['📱 Tomorrow by region (vertical)', 'Tomorrow in 14 regions'],
  week: ['📊 Week in review', 'Week in review: precipitation, the warmest and the coldest place'], snow: ['❄️ Snow in the mountains', 'Snow in the mountains: a week ago and now, snow depth forecast'], sky: ['🌌 Night sky', 'Night sky: where it is clear, sunset, sunrise, the Moon'],
  menu: '🆕 New videos', none: 'This video is still being made, try again later.' };
async function sendExtra(env, chat, lang, name, sched = false) {
  const wd = new Date(Date.now() + TZ * 3600e3).getUTCDay();
  if (sched && ((name === 'week' && wd !== 0) || (name === 'snow' && wd !== 6))) return { ok: true, skipped: true };  // the weekly ones: Sunday and Saturday
  const X = XVX[lang] || XVX.ru, L = lang === 'uz' ? 'uz' : 'ru';
  const b = await ghApi(env, 'branches/extra').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  if (!sha) return sched ? { ok: false } : tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const url = `https://raw.githubusercontent.com/${REPO}/${sha}/${name}_${L}.mp4`;
  if (!(await fetch(url, { method: 'HEAD' }).then(r => r.ok).catch(() => false))) return sched ? { ok: false } : tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  if (!sched) await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const vert = name === 'short';
  return tg(env, 'sendVideo', { chat_id: chat, video: url, supports_streaming: true, width: vert ? 1080 : 1920, height: vert ? 1920 : 1080, caption: `🎬 ${FLAG.UZ} <b>${vert && new Date(Date.now() + TZ * 3600e3).getUTCHours() < 12 ? { uz: 'Bugun 14 viloyatda', ru: 'Сегодня в 14 областях' }[L] : X[name][1]}</b>`, parse_mode: 'HTML' });
}
// the live city animations are gone (the load): the sections are deleted and the old posts are removed from the channel — the bot looks at the channel's posts
// backwards (10 per run, a copy of each goes to the admin and is deleted at once) and deletes the ones with the animation's caption
const CITY_CAP = /shahar ob-havosi jonli|погода в городе вживую/i;
const SAT_CAP = /Sun’iy yo‘ldosh|yo‘ldoshdan|Meteosat|EUMETSAT|Спутник ·|Спутник онлайн|Видео со спутника|Satellite ·/;  // not 🛰: it is in every post's promo line
async function satPurge(env) {  // once: look back through the channel's last 300 posts (8 a run; a copy goes to the admin to read the caption and is deleted at once) and delete the satellite ones
  const st = JSON.parse((await kv(env, 'satpurge') || '{}')); if (st.done) return; const admin = await kv(env, 'admin'); if (!admin) return;
  if (!st.top) { const m = await tg(env, 'sendMessage', { chat_id: CHAN, text: '.', disable_notification: true, nosig: true }); if (!m.ok) return; st.top = m.result.message_id; st.next = st.top - 1; st.del = []; await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: st.top }); }
  for (let k = 0; k < 8 && st.next > st.top - 300; k++, st.next--) {
    const f = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: st.next, disable_notification: true }); if (!f || !f.ok) continue;
    const x = f.result, cap = x.caption || x.text || ''; await tg(env, 'deleteMessage', { chat_id: admin, message_id: x.message_id });
    if ((x.video || x.animation || x.photo) && SAT_CAP.test(cap)) { const d = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: st.next }); st.del.push(`${st.next}${d.ok ? '' : '!'}`); }
  }
  if (st.next <= st.top - 300) st.done = new Date().toISOString();
  await setKv(env, 'satpurge', JSON.stringify(st));
}
async function cityPurgeTick(env) {
  const admin = await kv(env, 'admin'); if (!admin) return;
  await db(env);
  await env.DB.prepare("DELETE FROM notif WHERE sec IN ('c_tash', 'c_r1', 'c_r2')").run().catch(() => {});
  { const k0 = +(await kv(env, 'cpurge_br') || 0);  // the 15 branches with the finished videos: 5 a run
    if (k0 < 15) { for (let k = k0; k < Math.min(15, k0 + 5); k++) { const r = await ghApi(env, `git/refs/heads/city-${k}`, { method: 'DELETE' }); if (!r.ok && r.status !== 422 && r.status !== 404) console.log('cpurge branch', k, r.status); } await setKv(env, 'cpurge_br', String(k0 + 5)); } }
  let st = JSON.parse((await kv(env, 'cpurge') || 'null')); if (st && st.done) return;
  const look = async id => {  // the caption of a channel post, or null when there is no such post
    const r = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true });
    if (!r.ok) return null;
    await tg(env, 'deleteMessage', { chat_id: admin, message_id: r.result.message_id }).catch(() => {});
    return (r.result.caption || r.result.text || '') + (r.result.video ? ' ' : '');
  };
  if (!st) st = { probe: 40, hi: 0, miss: 0 };
  if (st.probe) {  // finding the newest post: upwards in steps of 40, 6 steps a run, until nothing exists for 3 steps in a row
    for (let n = 0; n < 6 && st.miss < 3; n++, st.probe += 40) { if ((await look(st.probe)) !== null) { st.hi = st.probe; st.miss = 0; } else st.miss++; if (st.probe > 2000 && !st.hi) st.miss = 3; }
    if (st.miss >= 3) st = { next: st.hi + 39, found: 0, del: 0, fail: 0 };
    await setKv(env, 'cpurge', JSON.stringify(st)); return;
  }
  for (let n = 0; n < 8 && st.next > 0; n++, st.next--) {
    const c = await look(st.next); if (c === null || !CITY_CAP.test(c)) continue;
    st.found++; const d = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: st.next });
    if (d.ok) st.del++; else { st.fail++; console.log('cpurge', st.next, d.description); }
  }
  if (st.next <= 0) { st.done = true; await tg(env, 'sendMessage', { chat_id: admin, text: `🧹 Видео «город вживую» в канале: найдено ${st.found}, удалено ${st.del}${st.fail ? `, не удалось ${st.fail} (проверьте право бота «удалять сообщения»)` : ''}.` }); }
  await setKv(env, 'cpurge', JSON.stringify(st));
}
async function extraMenu(env, chat, lang) {
  const X = XVX[lang] || XVX.ru, rows = [];
  for (let i = 0; i < XVN.length; i += 2) rows.push(XVN.slice(i, i + 2).map(n => ({ text: X[n][0], callback_data: `XV:${lang}:${n}` })));
  return tg(env, 'sendMessage', { chat_id: chat, text: `${X.menu} · ${FLAG.UZ} ${NAMES.UZ[lang]}`, reply_markup: { inline_keyboard: rows } });
}
// ---- (the broadcast-look maps «15 / 7 days, 72 / 48 hours» — tools/fox_maps.py, branch foxmaps — were removed on 06.12.2026)
const FXT = {
  ru: { v: '🎬 Прогноз · видео', p: '🖼 Прогноз · фото', mg: '📈 Метеограмма · 7 дней', d: { 15: '15 дней', 7: '7 дней', 72: '72 часа', 48: '48 часов' }, back: '⬅️ Назад', old: { prob: '🌧 Осадки', temp: '🌡 Температура', cloud: '☁️ Тучи и грозы', moist: '🧭 Откуда идёт влага' }, wait: 'Прогноз готовится — загляните через несколько минут.', capv: 'Узбекистан по областям: температура → осадки → порывы ветра', capp: 'Температура · осадки · порывы ветра по областям', h: '<b>{k}</b> — выберите срок' },
  uz: { v: '🎬 Prognoz · video', p: '🖼 Prognoz · foto', mg: '📈 Meteogramma · 7 kun', d: { 15: '15 kun', 7: '7 kun', 72: '72 soat', 48: '48 soat' }, back: '⬅️ Orqaga', old: { prob: '🌧 Yog‘in', temp: '🌡 Harorat', cloud: '☁️ Bulut va momaqaldiroq', moist: '🧭 Namlik qayerdan' }, wait: 'Prognoz tayyorlanmoqda — bir necha daqiqadan keyin qarang.', capv: 'O‘zbekiston viloyatlar bo‘yicha: harorat → yog‘in → shamol shiddati', capp: 'Harorat · yog‘in · shamol shiddati — viloyatlar bo‘yicha', h: '<b>{k}</b> — muddatni tanlang' },
  en: { v: '🎬 Forecast · video', p: '🖼 Forecast · photo', mg: '📈 Meteogram · 7 days', d: { 15: '15 days', 7: '7 days', 72: '72 hours', 48: '48 hours' }, back: '⬅️ Back', old: { prob: '🌧 Precipitation', temp: '🌡 Temperature', cloud: '☁️ Clouds and storms', moist: '🧭 Where moisture comes from' }, wait: 'The forecast is being made — look again in a few minutes.', capv: 'Uzbekistan by regions: temperature → precipitation → wind gusts', capp: 'Temperature · precipitation · wind gusts by regions', h: '<b>{k}</b> — choose the period' } };
// the foxmaps format (7 / 15 / 72 / 48 hours, videos and photos) is removed (06.12.2026): the second level now holds only what stays — the four map videos, and the week / 15-day chart pictures
const FXH = { ru: { v: '🎬 <b>Прогноз · видео</b> — что открыть?', p: '🖼 <b>Прогноз · фото</b> — что открыть?', gone: 'Этот формат больше не выпускается.' }, uz: { v: '🎬 <b>Prognoz · video</b> — nimani ochay?', p: '🖼 <b>Prognoz · foto</b> — nimani ochay?', gone: 'Bu format endi chiqarilmaydi.' }, en: { v: '🎬 <b>Forecast · video</b> — what to open?', p: '🖼 <b>Forecast · photo</b> — what to open?', gone: 'This format is no longer produced.' } };
async function fxMenu(env, chat, lang, mode) {
  const X = FXT[lang] || FXT.ru, H_ = FXH[lang] || FXH.ru, vid = mode === 'v';
  const rows = [[{ text: X.back, callback_data: `VM:${lang}:UZ` }, { text: (HK[lang] || HK.ru).home, callback_data: `HM:${lang}` }]];
  if (!vid) { const M = SUBM[lang] || SUBM.ru, u = await getUser(env, chat).catch(() => null), pl = u && u.place ? JSON.parse(u.place) : [41.311, 69.279]; rows.push([{ ...phBtn(lang, +pl[0], +pl[1]), text: M.photo }]);
    if (await radarInfo(env).catch(() => null)) rows.push([{ text: RDX[lang].btn, callback_data: `RX:${lang}` }]);
    if (await raIndex(env, chat).catch(() => null)) rows.push([{ text: RAX[lang].btn, callback_data: `RA:${lang}` }]); }
  if (vid) rows.push([{ text: X.old.prob, callback_data: `VP:${lang}:UZ` }, { text: X.old.temp, callback_data: `TV:${lang}:UZ` }], [{ text: X.old.cloud, callback_data: `CV:${lang}:UZ` }]);   // 21.12.2026 (the owner): «удали видео, откуда придёт влажность»
  return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', text: H_[vid ? 'v' : 'p'], reply_markup: { inline_keyboard: rows } });
}
const USB = { ru: '🎞 Видео · вся республика', uz: '🎞 Video · butun respublika', en: '🎞 Video · the whole republic' };
// the vertical story video of the day (tools/uz_story.py, branch ustory): Tashkent by districts, its region, all regions; day and night
async function ustoryInfo(env) {
  const b = await ghApi(env, 'branches/ustory').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; if (!sha) return null;
  const meta = await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/us.json`).then(r => r.ok ? r.json() : null).catch(() => null); return meta ? { sha, meta } : null;
}
// the caption of the story videos: the word «today / tomorrow» comes from the DAY OF THE VIDEO (it is built in the evening for the next day, so on its own day it is «today»), with the date, when it was built, and the source
function ustCap(meta, L, what, sub) {
  const today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), d = new Date(meta.day + 'T12:00:00Z'), wd = d.getUTCDay(), dm = `${String(d.getUTCDate()).padStart(2, '0')}.${String(d.getUTCMonth() + 1).padStart(2, '0')}`;
  const isToday = meta.day === today, W = { ru: isToday ? 'на сегодня' : 'на завтра', uz: isToday ? 'bugungi' : 'ertangi', en: isToday ? 'Today’s' : 'Tomorrow’s' }[L];
  const title = L === 'ru' ? `Погода ${W} · ${what.ru}` : L === 'uz' ? `${W[0].toUpperCase() + W.slice(1)} ob-havo · ${what.uz}` : `${W} weather · ${what.en}`;
  const mk = meta.made ? new Date(Date.parse(meta.made) + TZ * 3600e3) : null, mt = mk ? `${String(mk.getUTCHours()).padStart(2, '0')}:${String(mk.getUTCMinutes()).padStart(2, '0')}, ${String(mk.getUTCDate()).padStart(2, '0')}.${String(mk.getUTCMonth() + 1).padStart(2, '0')}` : '';
  const upd = { ru: `🕒 Обновлено: ${mt} (Asia/Tashkent) · каждый вечер на следующий день`, uz: `🕒 Yangilandi: ${mt} (Asia/Tashkent) · har kuni kechqurun keyingi kun uchun`, en: `🕒 Updated: ${mt} (Asia/Tashkent) · every evening for the next day` }[L];
  return `🎞 <b>${title}</b>\n📅 ${dm} (${(WDL[L][wd] || '').toLowerCase()})\n${sub}`;
}
async function sendUstory(env, chat, lang) {
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', info = await ustoryInfo(env), today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10);
  if (!info || info.meta.day < today) return tg(env, 'sendMessage', { chat_id: chat, text: { ru: 'Видео на завтра выходит каждый вечер, чуть позже будет готово.', uz: 'Ertangi video har kuni kechqurun chiqadi, birozdan keyin tayyor bo‘ladi.', en: 'The video for tomorrow comes out every evening, it will be ready a little later.' }[L] });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: `https://raw.githubusercontent.com/${REPO}/${info.sha}/us_${L}.mp4`, supports_streaming: true, width: 1080, height: 1920, duration: info.meta.duration || 30, caption: ustCap(info.meta, L, { ru: 'вся республика', uz: 'butun respublika', en: 'the whole republic' }, { ru: 'Ташкент, область и все регионы: день и ночь', uz: 'Toshkent, viloyat va barcha hududlar: kun va tun', en: 'Tashkent, its region and all regions: day and night' }[L]), parse_mode: 'HTML' });
}
// the video of one region by its districts and towns (tools/uz_story.py --regions, branch ustory: ur_<region id>_<lang>.mp4)
async function sendUregion(env, chat, lang, id) {
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', b = await ghApi(env, 'branches/ustory').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const meta = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/ur.json`).then(r => r.ok ? r.json() : null).catch(() => null) : null, today = new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10), m = meta && meta.regions && meta.regions[id];
  if (!m || meta.day < today) return tg(env, 'sendMessage', { chat_id: chat, text: { ru: 'Видео по районам выходит каждый вечер, чуть позже будет готово.', uz: 'Tumanlar bo‘yicha video har kuni kechqurun chiqadi, birozdan keyin tayyor bo‘ladi.', en: 'The video by district comes out every evening, it will be ready a little later.' }[L] });
  const A = await adminData(env, 'UZ'), r = A && A.adm1.find(a => a.id === id);
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: `https://raw.githubusercontent.com/${REPO}/${sha}/ur_${id}_${L}.mp4`, supports_streaming: true, width: 1080, height: 1920, duration: m.duration || 15, caption: ustCap({ day: meta.day, made: meta.made }, L, { ru: esc(r ? admName(r, L) : ''), uz: esc(r ? admName(r, L) : ''), en: esc(r ? admName(r, L) : '') }, { ru: 'по районам и городам: день и ночь', uz: 'tumanlar va shaharlar bo‘yicha: kun va tun', en: 'by district and town: day and night' }[L]), parse_mode: 'HTML' });
}
// every evening from 18:00 the owner gets the three videos in the bot, ready to put into the channel's story
async function ustoryOwner(env, now, day) {
  const key = `us_own_${day}`; if (now.getUTCHours() < 18 || (await kv(env, key))) return;
  const admin = await kv(env, 'admin'); if (!admin) return; const info = await ustoryInfo(env); if (!info || info.meta.day <= day) return;
  await setKv(env, key, '1');
  const media = ['uz', 'ru', 'en'].map((L, i) => ({ type: 'video', media: `https://raw.githubusercontent.com/${REPO}/${info.sha}/us_${L}.mp4`, width: 1080, height: 1920, duration: info.meta.duration || 30, supports_streaming: true, ...(i ? {} : { caption: `🎞 Видео для истории канала · ${info.meta.day} (uz · ru · en)` }) }));
  const r = await tg(env, 'sendMediaGroup', { chat_id: +admin, media }); if (!r.ok) { console.log('us owner', r.description); await setKv(env, key, ''); }
}
// the channel post (one post, three languages: three vertical videos in one album, the captions in the channel's three blocks); from 19:00, once a day
async function ustoryDel(env) {  // once: find the latest districts video in the channel (forwarded to the admin to read its caption) and delete it
  const st = JSON.parse((await kv(env, 'us_del_1220')) || '{}'); if (st.done) return; const admin = await kv(env, 'admin'); if (!admin) return;
  if (!st.top) { const m = await tg(env, 'sendMessage', { chat_id: CHAN, text: '.', disable_notification: true, nosig: true }); if (!m.ok) return; st.top = m.result.message_id; st.next = st.top - 1; await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: st.top }); }
  for (let k = 0; k < 15 && st.next > st.top - 90; k++, st.next--) {
    const f = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: st.next, disable_notification: true }); if (!f || !f.ok) continue;
    const x = f.result, cap = x.caption || ''; await tg(env, 'deleteMessage', { chat_id: admin, message_id: x.message_id });
    if (x.video && /Toshkent tumanlari, viloyat va butun respublika/.test(cap)) {
      const d = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: st.next }); st.done = `deleted ${st.next} ${d.ok ? 'ok' : d.description}`; break; }
  }
  if (!st.done && st.next <= st.top - 90) st.done = 'not found';
  await setKv(env, 'us_del_1220', JSON.stringify(st));
}
async function chanUstory(env, now, day) {
  const key = `chan_us_${day}`; if (now.getUTCHours() * 60 + now.getUTCMinutes() < 1240 || (await kv(env, key))) return;
  const info = await ustoryInfo(env); if (!info || info.meta.day <= day) return;
  await setKv(env, key, '1');
  const d = new Date(info.meta.day + 'T12:00:00Z'), wd = d.getUTCDay(), dm = `${d.getUTCDate()}.${String(d.getUTCMonth() + 1).padStart(2, '0')}`;
  const T = { uz: ['🇺🇿 <b>O‘zbekcha</b>', `🎞 <b>Ertangi ob-havo · ${dm} (${WDL.uz[wd].toLowerCase()})</b>`, 'Toshkent tumanlari, viloyat va butun respublika: kun va tun harorati.'], ru: ['🇷🇺 <b>Русский</b>', `🎞 <b>Погода на завтра · ${dm} (${WDL.ru[wd].toLowerCase()})</b>`, 'Ташкент по районам, область и вся республика: температура днём и ночью.'], en: ['🇬🇧 <b>English</b>', `🎞 <b>Tomorrow’s weather · ${dm} (${WDL.en[wd]})</b>`, 'Tashkent by district, its region and the whole republic: day and night temperatures.'] };
  const vu = L => `https://raw.githubusercontent.com/${REPO}/${info.sha}/us_${L}.mp4`, A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(x => x.ok ? x.json() : null).catch(() => null);
  const k1 = A && A.days ? A.days.indexOf(info.meta.day) : -1, capL = L => [`${T[L][1]}\n${T[L][2]}`, k1 >= 0 ? regBlock(A, k1, L) : ''].filter(Boolean).join('\n\n');  // tomorrow in the 14 regions, in the caption
  for (const L of ['ru', 'en']) await langKeep(env, 'us', L, capL(L), [vu(L)]);
  const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: vu('uz'), width: 1080, height: 1920, duration: info.meta.duration || 30, supports_streaming: true, nosig: true, reply_markup: chanKb('us'), parse_mode: 'HTML', caption: capL('uz') });
  if (!r.ok) { console.log('chan ustory', r.description); await setKv(env, key, ''); }
}
async function videoMenu(env, chat, lang, rid, u) {  // all the videos as one menu: two big buttons a row
  const X = VMX[lang] || VMX.ru, b = (t, k) => ({ text: X[t], callback_data: `${k}:${lang}:${rid}` }), pl = u && u.place ? JSON.parse(u.place) : null;
  const HZ = { ru: ['⏱ 48 часов · шаг 3 ч', '📅 7 дней · метеограмма', '— 15 дней —'], uz: ['⏱ 48 soat · 3 soatlik', '📅 7 kun · meteogramma', '— 15 kun —'], en: ['⏱ 48 hours · 3-hour steps', '📅 7 days · meteogram', '— 15 days —'] }[lang] || [];
  const rows = rid === 'UZ' ? [[{ text: FXT[lang].v, callback_data: `FX:${lang}:v` }, { text: FXT[lang].p, callback_data: `FX:${lang}:p` }], [{ text: FXT[lang].mg, callback_data: `MG:${lang}:list` }, { text: USB[lang] || USB.ru, callback_data: `US:${lang}:go` }]] : [[{ text: HZ[0], callback_data: `T:${lang}:${rid}` }, ...(rid === 'UZ' ? [{ text: HZ[1], callback_data: `MG:${lang}:list` }] : [])], [{ text: HZ[2], callback_data: `NOOP:${lang}:${rid}` }], [b('prob', 'VP'), b('temp', 'TV')], [b('cloud', 'CV'), ...(rid === 'UZ' ? [b('moist', 'MV')] : [])]];
  rows.push([{ text: ({ ru: '🌫 Туман · сутки', uz: '🌫 Tuman · sutka', en: '🌫 Fog · 24 h' })[lang] || '🌫 Fog', callback_data: `FG:${lang}:${rid}` }]);  // 18.12.2026: the risk, air, extra-videos and webcam buttons are gone (nobody used them)
  if (pl) rows[rows.length - 1].push({ ...pvBtn(lang, +pl[0], +pl[1]), text: X.place });
  rows.push([{ text: { ru: '📢 Все видео канала @osmon_obhavo', uz: '📢 Kanaldagi barcha videolar · @osmon_obhavo', en: '📢 All the channel’s videos · @osmon_obhavo' }[lang] || '📢 @osmon_obhavo', url: 'https://t.me/osmon_obhavo' }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: X.h.replace('{n}', `${FLAG[rid] || ''} ${NAMES[rid][lang]}`), parse_mode: 'HTML', reply_markup: { inline_keyboard: [...rows.filter(r => r.length), [{ text: (FXT[lang] || FXT.ru).back, callback_data: `C:${lang}:${rid}` }, { text: (HK[lang] || HK.ru).home, callback_data: `HM:${lang}` }]] } });
}
async function newVids(id, lang) {  // the 15-day videos in the new look that exist for the place: chance of precipitation, temperature, clouds
  const L = lang === 'uz' ? 'uz' : 'ru', urls = await Promise.all(['', '_t', '_c'].map(t => vidUrl(id, L, t)));
  return urls[0] ? urls.filter(Boolean) : [];
}
async function videoHub(env, chat, lang, rid, u) {
  const X = VHX[lang] || VHX.ru, L = lang === 'uz' ? 'uz' : 'ru', url = await vidUrl(rid, L);
  if (!url) return handle({ callback_query: { id: '0', from: { id: chat }, data: `V:${lang}:${rid}`, message: { chat: { id: chat, type: 'private' } } } }, env);
  const pl = u && u.place ? JSON.parse(u.place) : null, rows = [];
  // 20.12.2026 (the owner's plan): the moisture and «weeks» videos are out of the menu (duplicates of the 15 days)  // the satellite is gone (18.12.2026, the owner)
  if (pl) rows.push([{ ...pvBtn(lang, +pl[0], +pl[1]), text: X.place }]);
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: `${url}?v=${Math.floor(Date.now() / 1800e3)}`, caption: `🎬 ${FLAG[rid] || ''} <b>${NAMES[rid][lang]}</b> · ${X.cap}`, parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080,
    ...(rows.length ? { reply_markup: { inline_keyboard: rows } } : {}) });
}
async function sendMoist15(env, chat, lang, rid) {  // the long video: 15 days of rain, snow and wind (Uzbekistan: tools/moist15_video.py; elsewhere prob/moisture.py --days 15)
  const X = TJX[lang] || TJX.ru, L = lang === 'en' ? 'ru' : lang, url = rid === 'UZ' ? `${EVRAW}/m15/moist15_${L}.mp4` : `${base(env)}/prob/hr/${rid}_moist15_${L}.mp4`;
  const ok = await fetch(url, { method: 'HEAD' }).then(r => r.ok).catch(() => false);
  if (!ok) return tg(env, 'sendMessage', { chat_id: chat, text: X.m15none });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: `${url}?v=${fresh()}`, caption: `📅 ${FLAG[rid]} ${NAMES[rid][lang]} · ${X.moist15}`, supports_streaming: true });
}
let TJ_CACHE = null;
async function sendTrajLite(env, chat, lang, rid) {  // the morning 🧭: only the video, with buttons for the rest
  if (rid === 'UZ') return sendMoist15(env, chat, lang, rid);  // the new look
  const X = TJX[lang] || TJX.ru, L = lang === 'en' ? 'ru' : lang;
  if (!TJ_CACHE || TJ_CACHE.t < Date.now() - 600e3) TJ_CACHE = { t: Date.now(), J: {} };
  if (!(rid in TJ_CACHE.J)) TJ_CACHE.J[rid] = await trajData(env, rid);
  const J = TJ_CACHE.J[rid], v = encodeURIComponent(J ? J.run : fresh());
  return tg(env, 'sendVideo', { chat_id: chat, video: `${base(env)}/prob/hr/${rid}_moist_${L}.mp4?v=${v}`, caption: `🧭 ${FLAG[rid]} ${NAMES[rid][lang]} · ${X.moist}`, supports_streaming: true,
    reply_markup: { inline_keyboard: [[{ text: X.m15, callback_data: `MV:${lang}:${rid}` }], ...moistBtns(env, lang, rid, chat)] } });
}
async function sendTraj(env, chat, lang, rid) {
  if (rid === 'UZ') return sendMoist15(env, chat, lang, rid);  // the new look
  const X = TJX[lang] || TJX.ru, J = await trajData(env, rid);
  if (!J || !J.items.length) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  // first the moving picture of the moisture coming in (prob/moisture.py), then the map of the air's paths
  const L = lang === 'en' ? 'ru' : lang, v = encodeURIComponent(J.run);
  // the 3-day video, then the 15-day one (the old map of the paths is gone: the videos show them)
  await tg(env, 'sendVideo', { chat_id: chat, video: `${base(env)}/prob/hr/${rid}_moist_${L}.mp4?v=${v}`, caption: `💧 ${FLAG[rid]} ${NAMES[rid][lang]} · ${X.moist}`, supports_streaming: true,
    reply_markup: { inline_keyboard: [[{ text: X.acc, callback_data: `AV:${lang}:${rid}` }], ...moistBtns(env, lang, rid, chat)] } });
  await sendMoist15(env, chat, lang, rid);
  const seen = new Set(), lines = [...J.items].sort((a, b) => a.k - b.k || b.p - a.p).filter(it => !seen.has(it.city.ru + it.day) && seen.add(it.city.ru + it.day)).slice(0, 10)
    .map(it => `<b>${esc(it.city[lang] || it.city.ru)} · ${dayLabel(it.day, lang)} · ${it.snow ? '❄' : '☂'} ${it.p}%</b>\n🧭 ${esc(it.text[lang] || it.text.ru)}`);
  return tg(env, 'sendMessage', { chat_id: chat, text: [`🧭 <b>${X.title}</b>`, '', lines.join('\n\n'), '', `<i>${X.foot}</i>`].join('\n').slice(0, 4000), parse_mode: 'HTML' });
}

/* ---------- 🚗 the weather along a route (paid, one month by Telegram Stars) ----------
   "из Самарканда в Ташкент завтра в 8" / "Samarqanddan Toshkentga ertaga 8:00": the weather at the cities along the road at the time
   the car is there (ECMWF IFS HRES hourly points, branch "points", 7 days), the risks, and the best hour to leave within 48 hours. */
const ROUTE_STARS = 120, ROUTE_STARS_REF = 80, ROUTE_DAYS = 30;  // a month in Telegram Stars: about 30 000 so'm, and 20 000 (a third off) once a friend has joined by the person's link; check the Stars rate before launch
const RT_CITIES = { tashkent: ['ташкент', 'toshkent', 'tashkent'], samarkand: ['самарканд', 'samarqand', 'samarkand'], bukhara: ['бухар', 'buxoro', 'bukhara'], andijan: ['андижан', 'andijon', 'andijan'],
  fergana: ['фергана', 'fargona', 'fergana', 'farg'], namangan: ['наманган', 'namangan'], karshi: ['карши', 'qarshi', 'karshi'], termez: ['термез', 'termiz', 'termez'], jizzakh: ['джизак', 'жизак', 'jizzax', 'jizzakh'],
  gulistan: ['гулистан', 'guliston', 'gulistan'], navoi: ['навои', 'навой', 'navoiy', 'navoi'], urgench: ['ургенч', 'urganch', 'urgench'], nukus: ['нукус', 'nukus'], nurafshon: ['нурафшан', 'nurafshon', 'nurafshan'], chimgan: ['чимган', 'chimyon', 'chimgan'] };
const RT_NAME = { tashkent: ['Ташкент', 'Toshkent'], samarkand: ['Самарканд', 'Samarqand'], bukhara: ['Бухара', 'Buxoro'], andijan: ['Андижан', 'Andijon'], fergana: ['Фергана', 'Farg‘ona'], namangan: ['Наманган', 'Namangan'], karshi: ['Карши', 'Qarshi'],
  termez: ['Термез', 'Termiz'], jizzakh: ['Джизак', 'Jizzax'], gulistan: ['Гулистан', 'Guliston'], navoi: ['Навои', 'Navoiy'], urgench: ['Ургенч', 'Urganch'], nukus: ['Нукус', 'Nukus'], nurafshon: ['Нурафшан', 'Nurafshon'], chimgan: ['Чимган', 'Chimyon'] };
const RTX = {
  ru: { btn: '🚗 Погода по маршруту', ask: '🚗 <b>Погода по маршруту</b>\nНапишите, куда и когда едете, например:\n<i>из Самарканда в Ташкент завтра в 8:00</i>\nЯ посчитаю погоду по дороге на момент, когда вы будете в каждом городе, и подскажу лучшее время выезда. До 5 дней вперёд.',
    paywall: '🔒 <b>Погода по маршруту</b> — платная функция.\nПодписка на 30 дней: 30 000 сумов ≈ {n} ⭐ (Telegram Stars). Без ограничений по числу маршрутов.\nЧто вы получите: погоду в городах по дороге на момент проезда, риски (снег, гололёд, ветер, туман) и лучшее время выезда.', pay: '⭐ Подписка · {n} Stars', today: 'сегодня', tomorrow: 'завтра',
    wd: ['воскресенье', 'понедельник', 'вторник', 'среду', 'четверг', 'пятницу', 'субботу'], dep: 'Выезд', way: 'в пути около', km: 'км', h: 'ч', m: 'мин', none: 'Не нашёл два города в сообщении. Пример: из Самарканда в Ташкент завтра в 8:00.', far: 'Погоду по маршруту считаю на 5 дней вперёд — выберите время ближе.', nodata: 'Данные пока не готовы, попробуйте через несколько минут.', past: 'Это время уже прошло — укажите время позже.',
    dry: 'без осадков', rain: 'дождь', snow: 'снег', wind: 'ветер', ms: 'м/с', fog: 'возможен туман', ice: 'возможен гололёд', ok: 'Погода по дороге спокойная, можно ехать.', warn: 'Будьте внимательны:', best: 'Лучшее время выезда в ближайшие двое суток', bestNow: 'Ваше время выезда — одно из лучших.', score: ['спокойная дорога', 'есть риски', 'сложная дорога'], foot: 'Расчёт по прямой между городами и средней скорости 75 км/ч; точная дорога может отличаться. Данные ECMWF. Неофициальный прогноз.', slow: 'Снижайте скорость', ret: 'Подписка действует до {d}.' },
  uz: { btn: '🚗 Yo‘l bo‘yicha ob-havo', ask: '🚗 <b>Yo‘l bo‘yicha ob-havo</b>\nQayerga va qachon ketayotganingizni yozing, masalan:\n<i>Samarqanddan Toshkentga ertaga 8:00</i>\nYo‘ldagi har bir shaharda siz bo‘ladigan paytdagi ob-havoni hisoblab, eng yaxshi jo‘nash vaqtini aytaman. 5 kungacha.',
    paywall: '🔒 <b>Yo‘l bo‘yicha ob-havo</b> — pullik xizmat.\n30 kunlik obuna: 30 000 so‘m ≈ {n} ⭐ (Telegram Stars). Yo‘nalishlar soni cheklanmagan.\nSiz olasiz: yo‘ldagi shaharlarda o‘tish vaqtidagi ob-havo, xavflar (qor, muzlama, shamol, tuman) va eng yaxshi jo‘nash vaqti.', pay: '⭐ Obuna · {n} Stars', today: 'bugun', tomorrow: 'ertaga',
    wd: ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'], dep: 'Jo‘nash', way: 'yo‘lda taxminan', km: 'km', h: 'soat', m: 'daqiqa', none: 'Xabarda ikkita shahar topmadim. Masalan: Samarqanddan Toshkentga ertaga 8:00.', far: 'Yo‘l bo‘yicha ob-havoni 5 kunga hisoblayman — yaqinroq vaqtni tanlang.', nodata: 'Ma’lumot hali tayyor emas, bir necha daqiqadan keyin urinib ko‘ring.', past: 'Bu vaqt o‘tib ketgan — keyinroq vaqt yozing.',
    dry: 'yog‘insiz', rain: 'yomg‘ir', snow: 'qor', wind: 'shamol', ms: 'm/s', fog: 'tuman bo‘lishi mumkin', ice: 'muzlama mumkin', ok: 'Yo‘ldagi ob-havo tinch, yo‘lga chiqish mumkin.', warn: 'Ehtiyot bo‘ling:', best: 'Keyingi ikki kunda eng yaxshi jo‘nash vaqti', bestNow: 'Sizning jo‘nash vaqtingiz eng yaxshilardan biri.', score: ['yo‘l tinch', 'xavflar bor', 'yo‘l qiyin'], foot: 'Hisob shaharlar orasidagi to‘g‘ri chiziq va o‘rtacha 75 km/soat tezlik bo‘yicha; haqiqiy yo‘l farq qilishi mumkin. ECMWF ma’lumoti. Norasmiy prognoz.', slow: 'Tezlikni kamaytiring', ret: 'Obuna {d} gacha amal qiladi.' },
  en: { btn: '🚗 Weather along a route', ask: '🚗 <b>Weather along a route</b>\nWrite where and when you are going, for example:\n<i>from Samarkand to Tashkent tomorrow at 8:00</i>\nI will work out the weather along the road for the moment you reach each city and suggest the best time to leave. Up to 5 days ahead.',
    paywall: '🔒 <b>Weather along a route</b> is a paid feature.\n30-day subscription: 30,000 sum ≈ {n} ⭐ (Telegram Stars). No limit on the number of routes.\nYou get: the weather in the cities along the way at the time you pass, the risks (snow, ice, wind, fog) and the best time to leave.', pay: '⭐ Subscribe · {n} Stars', today: 'today', tomorrow: 'tomorrow',
    wd: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'], dep: 'Departure', way: 'on the road about', km: 'km', h: 'h', m: 'min', none: 'I could not find two cities in the message. Example: from Samarkand to Tashkent tomorrow at 8:00.', far: 'I work out route weather for 5 days ahead — choose a nearer time.', nodata: 'The data is not ready yet, try again in a few minutes.', past: 'That time has passed — give a later time.',
    dry: 'dry', rain: 'rain', snow: 'snow', wind: 'wind', ms: 'm/s', fog: 'fog possible', ice: 'ice possible', ok: 'The weather along the road is calm, you can go.', warn: 'Be careful:', best: 'The best time to leave in the next two days', bestNow: 'Your departure time is one of the best.', score: ['calm road', 'some risks', 'difficult road'], foot: 'Calculated on the straight line between cities at an average 75 km/h; the real road may differ. ECMWF data. Unofficial forecast.', slow: 'Slow down', ret: 'The subscription is valid until {d}.' } };
const rtNorm = t => String(t).toLowerCase().replace(/ё/g, 'е').replace(/[ʻʼ’‘`']/g, '');
function parseRoute(text) {
  const t = rtNorm(text); if (t.length > 160) return null;
  const hits = []; for (const [id, al] of Object.entries(RT_CITIES)) { let best = -1; for (const a of al) { const i = t.indexOf(a); if (i >= 0 && (best < 0 || i < best)) best = i; } if (best >= 0) hits.push([best, id]); }
  hits.sort((a, b) => a[0] - b[0]); if (hits.length < 2) return null;
  const from = hits[0][1], to = hits[1][1]; if (from === to) return null;
  // the day
  let day = 0, dayGiven = false;
  if (/послезавтра|indinga|day after tomorrow/.test(t)) { day = 2; dayGiven = true; } else if (/завтра|ertaga|tomorrow/.test(t)) { day = 1; dayGiven = true; } else if (/сегодня|bugun|today/.test(t)) { day = 0; dayGiven = true; }
  else { const WD = [['воскрес', 'yakshanba', 'sunday'], ['понедел', 'dushanba', 'monday'], ['вторник', 'seshanba', 'tuesday'], ['сред', 'chorshanba', 'wednesday'], ['четверг', 'payshanba', 'thursday'], ['пятниц', 'juma', 'friday'], ['суббот', 'shanba', 'saturday']];
    const w = WD.findIndex(a => a.some(x => t.includes(x))); if (w >= 0) { const nowWd = new Date(Date.now() + TZ * 3600e3).getUTCDay(); day = (w - nowWd + 7) % 7; dayGiven = true; } }
  // the time
  let hh = null, mm = 0, m;
  if ((m = t.match(/\b(\d{1,2})[:.](\d{2})\b/))) { hh = +m[1]; mm = +m[2]; }
  else if ((m = t.match(/(?:^|\s)(?:в|к|soat|at)\s*(\d{1,2})(?!\d)/)) || (m = t.match(/\b(\d{1,2})\s*(?:час|soat|утра|вечера|дня|ночи)/))) hh = +m[1];
  if (hh != null && /вечера|дня/.test(t) && hh < 12) hh += 12;
  if (hh != null && /\bpm\b/.test(t) && hh < 12) hh += 12;
  if (hh == null) hh = /утр|ertalab|tong|morning/.test(t) ? 8 : /днем|кунд|kunduz|tush|afternoon/.test(t) ? 13 : /вечер|kech|evening/.test(t) ? 18 : /ночь|ночью|tun|night/.test(t) ? 23 : null;
  if (hh == null || hh > 23 || mm > 59) hh = null;
  return { from, to, day, dayGiven, hh, mm };
}
let RT_CACHE = null;
async function rtPoints(env) {
  if (RT_CACHE && Date.now() - RT_CACHE.t < 600e3) return RT_CACHE.d;
  const b = await ghApi(env, 'branches/points').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const d = await fetch(`https://raw.githubusercontent.com/${REPO}/${sha || 'points'}/points.json`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (d && d.points) RT_CACHE = { t: Date.now(), d }; return d;
}
const rtKm = (a, b) => { const R = 6371, r = x => x * Math.PI / 180, dl = r(b.lat - a.lat), dn = r(b.lon - a.lon), h = Math.sin(dl / 2) ** 2 + Math.cos(r(a.lat)) * Math.cos(r(b.lat)) * Math.sin(dn / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); };
function rtStops(D, from, to) {
  const W = D.where, A = W[from], B = W[to]; if (!A || !B) return null;
  const km = rtKm(A, B) * 1.25, cl = Math.cos(A.lat * Math.PI / 180), ax = A.lon * cl, bx = B.lon * cl, vx = bx - ax, vy = B.lat - A.lat, vv = vx * vx + vy * vy;
  const st = [{ id: from, f: 0 }, { id: to, f: 1 }];
  for (const [id, p] of Object.entries(W)) { if (id === from || id === to) continue;
    const f = ((p.lon * cl - ax) * vx + (p.lat - A.lat) * vy) / vv; if (f <= 0.08 || f >= 0.92) continue;
    const px = ax + f * vx, py = A.lat + f * vy, dkm = Math.hypot((p.lon * cl - px) * 111, (p.lat - py) * 111); if (dkm < 45) st.push({ id, f }); }
  return { km, stops: st.sort((a, b) => a.f - b.f) };
}
// the weather of a point at a local time (hours from the first hour of the data)
function rtAt(D, id, t0, ms) {
  const P = D.points[id]; if (!P) return null; const i = Math.round((ms - t0) / 3600e3); if (i < 0 || i >= P.time.length) return null;
  const sum = (k, a, b) => { let s = 0; for (let j = Math.max(0, a); j <= Math.min(P.time.length - 1, b); j++) s += +P[k][j] || 0; return s; };
  const T = +P.temperature_2m[i], pr = sum('precipitation', i - 1, i + 1) / 3, sn = sum('snowfall', i - 1, i + 1) / 3, g = +P.wind_gusts_10m[i], w = +P.wind_speed_10m[i], dp = +P.dew_point_2m[i], cc = +P.cloud_cover_total[i];
  const wet = pr >= 0.2, snow = wet && (sn > 0.05 || T <= 0.5), ice = wet && T >= -2 && T <= 1 || (T <= -4 && wet), fog = !wet && T - dp < 1 && w < 3 && T < 12;
  let r = 0; if (wet) r += snow ? 3 : pr >= 1 ? 2 : 1; if (ice) r += 3; if (g >= 15) r += 2; else if (g >= 11) r += 1; if (fog) r += 1;
  return { T, pr, wet, snow, ice, fog, g, w, cc, r };
}
async function sendRoute(env, chat, lang, R) {
  const X = RTX[lang] || RTX.ru, L = lang === 'uz' ? 1 : 0, D = await rtPoints(env);
  if (!D) return tg(env, 'sendMessage', { chat_id: chat, text: X.nodata });
  const t0 = Date.parse(D.points[Object.keys(D.points)[0]].time[0] + ':00Z') - TZ * 3600e3;  // the data's first hour (local clock) as a real instant
  const nowL = Date.now(), loc0 = new Date(nowL + TZ * 3600e3);
  let dep; { const d = new Date(Date.UTC(loc0.getUTCFullYear(), loc0.getUTCMonth(), loc0.getUTCDate() + R.day, R.hh == null ? loc0.getUTCHours() + 1 : R.hh, R.hh == null ? 0 : R.mm)); dep = d.getTime() - TZ * 3600e3; }
  if (R.hh != null && !R.dayGiven && dep < nowL - 1800e3) dep += 86400e3;  // "в 8" said in the evening: tomorrow
  if (dep < nowL - 3600e3) return tg(env, 'sendMessage', { chat_id: chat, text: X.past });
  if (dep > nowL + 120 * 3600e3) return tg(env, 'sendMessage', { chat_id: chat, text: X.far });
  const rt = rtStops(D, R.from, R.to); if (!rt) return tg(env, 'sendMessage', { chat_id: chat, text: X.nodata });
  const mins = Math.round(rt.km / 75 * 60), clock = ms => new Date(ms + TZ * 3600e3).toISOString().slice(11, 16);
  const eval1 = d0 => rt.stops.map(s => ({ s, ms: d0 + s.f * mins * 60e3, w: rtAt(D, s.id, t0, d0 + s.f * mins * 60e3) }));
  const run = eval1(dep); if (run.some(x => !x.w)) return tg(env, 'sendMessage', { chat_id: chat, text: X.far });
  const score = r => r.reduce((a, x) => a + x.w.r, 0), sc = score(run), lvl = sc <= 1 ? 0 : sc <= 5 ? 1 : 2, dot = ['🟢', '🟡', '🔴'][lvl];
  const dayLbl = ms => { const a = new Date(ms + TZ * 3600e3), b = new Date(nowL + TZ * 3600e3), dd = Math.round((Date.UTC(a.getUTCFullYear(), a.getUTCMonth(), a.getUTCDate()) - Date.UTC(b.getUTCFullYear(), b.getUTCMonth(), b.getUTCDate())) / 86400e3);
    return dd === 0 ? X.today : dd === 1 ? X.tomorrow : `${String(a.getUTCDate()).padStart(2, '0')}.${String(a.getUTCMonth() + 1).padStart(2, '0')}`; };
  const cond = w => w.ice ? `${w.snow ? X.snow : X.rain}, ${X.ice}` : w.wet ? (w.snow ? X.snow : X.rain) : w.fog ? X.fog : X.dry;
  const lines = run.map(x => `<code>${clock(x.ms)}</code> <b>${RT_NAME[x.s.id][L]}</b> · ${t0s(x.w.T)} · ${cond(x.w)}${x.w.g >= 11 ? ` · ${X.wind} ${Math.round(x.w.g)} ${X.ms}` : ''}`);
  const warns = []; if (run.some(x => x.w.snow)) warns.push(X.snow); if (run.some(x => x.w.ice)) warns.push(X.ice); if (run.some(x => x.w.g >= 15)) warns.push(X.wind); if (run.some(x => x.w.fog)) warns.push(X.fog);
  // the best hour to leave: every 2 hours of the next 48
  let best = null; for (let k = 0; k <= 24; k++) { const d0 = Math.ceil(Math.max(nowL, dep - 12 * 3600e3) / 3600e3) * 3600e3 + k * 2 * 3600e3; if (d0 > nowL + 120 * 3600e3) break; const e = eval1(d0); if (e.some(x => !x.w)) continue; const s = score(e); if (!best || s < best.s || (s === best.s && Math.abs(d0 - dep) < Math.abs(best.d - dep))) best = { d: d0, s }; }
  const head = `🚗 <b>${RT_NAME[R.from][L]} → ${RT_NAME[R.to][L]}</b>\n${X.dep}: ${dayLbl(dep)}, ${clock(dep)} · ${X.way} ${Math.floor(mins / 60)} ${X.h} ${mins % 60} ${X.m} (${Math.round(rt.km)} ${X.km})`;
  const sum = `${dot} <b>${X.score[lvl]}</b>${warns.length ? `\n${X.warn} ${[...new Set(warns)].join(', ')}.` : `\n${X.ok}`}`;
  const bst = best && best.s < sc ? `\n\n🕒 ${X.best}: <b>${dayLbl(best.d)}, ${clock(best.d)}</b>` : best ? `\n\n🕒 ${X.bestNow}` : '';
  return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', text: [head, '', ...lines, '', sum + bst, '', `<i>${X.foot}</i>`].join('\n') });
}
const t0s = v => { const r = Math.round(v); return r === 0 ? '0°' : `${r > 0 ? '+' : '−'}${Math.abs(r)}°`; };
async function subUntil(env, chat) { return +(await kv(env, `sub_${chat}`) || 0); }
async function routeEntry(env, chat, lang, R, admin) {
  const X = RTX[lang] || RTX.ru;
  if (String(chat) === String(admin) || (await subUntil(env, chat)) > Date.now()) return sendRoute(env, chat, lang, R);
  return routePaywall(env, chat, lang);
}
const refCount = async (env, chat) => +(await kv(env, `refs_${chat}`) || 0);
const REFX = { ru: { btn: '👥 Пригласить друга: −33%', msg: '👥 <b>Пригласите друга — подписка дешевле на треть</b>\nОтправьте другу эту ссылку. Когда он запустит бота, ваша подписка станет 20 000 сумов вместо 30 000 (≈ {n} ⭐).\n\n{l}\n\nПриглашено друзей: <b>{c}</b>', joined: '🎉 По вашей ссылке в бота пришёл друг! Теперь подписка на «Погоду по маршруту» для вас на треть дешевле.' },
  uz: { btn: '👥 Do‘st taklif qilish: −33%', msg: '👥 <b>Do‘stingizni taklif qiling — obuna uchdan bir arzonroq</b>\nUshbu havolani do‘stingizga yuboring. U botni ishga tushirganda sizning obunangiz 30 000 so‘m o‘rniga 20 000 so‘m bo‘ladi (≈ {n} ⭐).\n\n{l}\n\nTaklif qilingan do‘stlar: <b>{c}</b>', joined: '🎉 Havolangiz orqali botga do‘stingiz keldi! Endi «Yo‘l bo‘yicha ob-havo» obunasi siz uchun uchdan bir arzon.' },
  en: { btn: '👥 Invite a friend: −33%', msg: '👥 <b>Invite a friend — a third off the subscription</b>\nSend this link to a friend. When they start the bot, your subscription costs 20 000 so‘m instead of 30 000 (≈ {n} ⭐).\n\n{l}\n\nFriends invited: <b>{c}</b>', joined: '🎉 A friend joined by your link! The route-weather subscription is now a third cheaper for you.' } };
const refLink = chat => `https://t.me/ObHavo_ECMWF_bot?start=ref_${chat}`;
async function sendInvite(env, chat, lang) {
  const X = REFX[lang] || REFX.ru, c = await refCount(env, chat);
  return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', disable_web_page_preview: true, text: X.msg.replace('{n}', ROUTE_STARS_REF).replace('{l}', refLink(chat)).replace('{c}', c) });
}
async function refCapture(env, msg, u) {  // /start ref_<id> by a new user: remember who invited, tell the inviter
  const m = (msg.text || '').match(/^\/start(?:@\w+)?\s+ref_(\d+)/); if (!m || u) return;
  const inv = +m[1], me = msg.chat.id; if (!inv || inv === me || (await kv(env, `refby_${me}`))) return;
  await setKv(env, `refby_${me}`, String(inv)); await setKv(env, `refs_${inv}`, String((await refCount(env, inv)) + 1));
  const iu = await getUser(env, inv), L = (iu && iu.lang) || 'ru'; await tg(env, 'sendMessage', { chat_id: inv, text: (REFX[L] || REFX.ru).joined }).catch(() => null);
}
async function routePaywall(env, chat, lang) {
  const stars = (await refCount(env, chat)) > 0 ? ROUTE_STARS_REF : ROUTE_STARS;
  const X = RTX[lang] || RTX.ru, r = await tg(env, 'createInvoiceLink', { title: lang === 'uz' ? 'Yo‘l bo‘yicha ob-havo · 30 kun' : 'Погода по маршруту · 30 дней', description: lang === 'uz' ? 'Cheksiz yo‘nalishlar, 30 kun' : 'Любое число маршрутов, 30 дней', payload: `route30:${chat}`, currency: 'XTR', prices: [{ label: '30', amount: stars }], subscription_period: ROUTE_DAYS * 86400 });
  const kb = r.ok ? { inline_keyboard: [[{ text: X.pay.replace('{n}', stars), url: r.result }], ...(stars === ROUTE_STARS ? [[{ text: (REFX[lang] || REFX.ru).btn, callback_data: `RF:${lang}:x` }]] : [])] } : undefined;
  return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', text: X.paywall.replace('{n}', stars), ...(kb ? { reply_markup: kb } : {}) });
}
async function routePayment(env, msg) {
  const p = msg.successful_payment, chat = msg.chat.id; if (!p || !/^route30:/.test(p.invoice_payload || '')) return;
  const until = p.subscription_expiration_date ? p.subscription_expiration_date * 1000 : Date.now() + ROUTE_DAYS * 86400e3;
  await setKv(env, `sub_${chat}`, String(until));
  const u = await getUser(env, chat), lang = (u && u.lang) || 'ru', d = new Date(until + TZ * 3600e3).toISOString().slice(0, 10);
  return tg(env, 'sendMessage', { chat_id: chat, text: `✅ ${(RTX[lang] || RTX.ru).ret.replace('{d}', d)}\n${(RTX[lang] || RTX.ru).ask.replace(/<\/?[bi]>/g, '')}` });
}

/* ---------- the weather at the person's place: a word only when it matters ----------
   At each entry (/start, or the first message of the day) the bot asks where the person is; the place they send is
   watched until the next time: rain or snow starting (or within the hour), a thunderstorm, great heat, hard frost,
   strong wind. Normal weather: silence. Night (23:00–07:00): silence. Open-Meteo, checked every 20 minutes. */
const WATCH_CRON = '10,30,50 * * * *';
const WX = {
  ru: { ask: '📍 <b>Где вы сейчас?</b>\nОтправьте своё место — я сообщу, если начнётся дождь или снег, будет гроза, сильная жара, мороз или ветер. В обычную погоду писать не буду.', send: '📍 Отправить моё место', sameP: '✅ Я там же: ', off: '🔕 Не предупреждать',
    onOk: '🔔 Слежу за погодой: <b>{p}</b>\nСообщу, если начнётся дождь или снег, гроза рядом (до 20 км), сильная жара, мороз, сильный ветер, резкая смена температуры, опасность селей или подъём рек. В обычную погоду — тишина, ночью тоже.', offOk: '🔕 Хорошо, предупреждать не буду. Включить снова — отправьте 📍 своё место.', here: 'ваше место',
    rainSoon: '🌧 <b>{p}</b>: примерно через {m} мин начнётся дождь', snowSoon: '🌨 <b>{p}</b>: примерно через {m} мин начнётся снег', rainNow: '🌧 <b>{p}</b>: у вас начался дождь', snowNow: '🌨 <b>{p}</b>: у вас пошёл снег',
    storm: '⛈ <b>{p}</b>: гроза в ближайший час — лучше быть в помещении', heat: '🥵 <b>{p}</b>: очень жарко — {t}, ощущается как {f}. Пейте воду, в полдень лучше в тень', cold: '🥶 <b>{p}</b>: сильный мороз — {t}, ощущается как {f}. Одевайтесь теплее', wind: '💨 <b>{p}</b>: сильный ветер, порывы до {w} м/с',
    stormNear: '⚡ <b>{p}</b>: гроза в ~20 км от вас ({d}) — может дойти в ближайший час', colder: '🥶 <b>{p}</b>: завтра резко холоднее — днём {b} вместо {a} сегодня ({x})', warmer: '🌡 <b>{p}</b>: завтра резко теплее — днём {b} вместо {a} сегодня (+{x}°)',
    mud: '⚠️ <b>{p}</b>: {d} сильный дождь — до {mm} мм. В горах и предгорьях опасность селей и камнепадов: не останавливайтесь у русел и в саях', flood: '🌊 <b>{p}</b>: реки поднимаются — расход воды в {k} раза выше обычного ({d}). Держитесь подальше от берегов', dirs: ['на севере', 'на востоке', 'на юге', 'на западе'], tmw: 'завтра', tdy: 'сегодня' },
  uz: { ask: '📍 <b>Hozir qayerdasiz?</b>\nJoyingizni yuboring — yomg‘ir yoki qor boshlansa, momaqaldiroq, kuchli issiq, sovuq yoki shamol bo‘lsa xabar beraman. Oddiy ob-havoda yozmayman.', send: '📍 Joyimni yuborish', sameP: '✅ O‘sha joydaman: ', off: '🔕 Ogohlantirmaslik',
    onOk: '🔔 Ob-havoni kuzataman: <b>{p}</b>\nYomg‘ir yoki qor boshlansa, yaqinda (20 km gacha) momaqaldiroq, kuchli issiq, sovuq, kuchli shamol, haroratning keskin o‘zgarishi, sel xavfi yoki daryolar ko‘tarilsa xabar beraman. Oddiy ob-havoda va kechasi — jimlik.', offOk: '🔕 Yaxshi, ogohlantirmayman. Qayta yoqish — 📍 joyingizni yuboring.', here: 'joyingiz',
    rainSoon: '🌧 <b>{p}</b>: taxminan {m} daqiqadan keyin yomg‘ir boshlanadi', snowSoon: '🌨 <b>{p}</b>: taxminan {m} daqiqadan keyin qor boshlanadi', rainNow: '🌧 <b>{p}</b>: yomg‘ir boshlandi', snowNow: '🌨 <b>{p}</b>: qor yog‘a boshladi',
    storm: '⛈ <b>{p}</b>: yaqin bir soatda momaqaldiroq — xonada bo‘lgan ma’qul', heat: '🥵 <b>{p}</b>: juda issiq — {t}, {f} kabi seziladi. Suv iching, tushda soyada bo‘ling', cold: '🥶 <b>{p}</b>: qattiq sovuq — {t}, {f} kabi seziladi. Issiq kiyining', wind: '💨 <b>{p}</b>: kuchli shamol, {w} m/s gacha',
    stormNear: '⚡ <b>{p}</b>: sizdan ~20 km da momaqaldiroq ({d}) — bir soat ichida yetib kelishi mumkin', colder: '🥶 <b>{p}</b>: ertaga keskin sovuqroq — kunduzi bugungi {a} o‘rniga {b} ({x})', warmer: '🌡 <b>{p}</b>: ertaga keskin issiqroq — kunduzi bugungi {a} o‘rniga {b} (+{x}°)',
    mud: '⚠️ <b>{p}</b>: {d} kuchli yomg‘ir — {mm} mm gacha. Tog‘ va tog‘oldi hududlarida sel va tosh ko‘chishi xavfi: soy va o‘zanlar yonida to‘xtamang', flood: '🌊 <b>{p}</b>: daryolar ko‘tarilmoqda — suv sarfi odatdagidan {k} barobar ko‘p ({d}). Qirg‘oqlardan uzoqroq turing', dirs: ['shimolda', 'sharqda', 'janubda', 'g‘arbda'], tmw: 'ertaga', tdy: 'bugun' },
  en: { ask: '📍 <b>Where are you now?</b>\nSend your location — I will tell you if rain or snow starts, or there is a thunderstorm, great heat, frost or wind. In normal weather I stay quiet.', send: '📍 Send my location', sameP: '✅ I am in the same place: ', off: '🔕 Do not warn me',
    onOk: '🔔 Watching the weather: <b>{p}</b>\nI will tell you if rain or snow starts, a thunderstorm comes within 20 km, great heat, frost, strong wind, a sharp temperature change, mudflow danger or rising rivers. In normal weather and at night — silence.', offOk: '🔕 OK, I will not warn you. To turn it on again, send your 📍 location.', here: 'your location',
    rainSoon: '🌧 <b>{p}</b>: rain will start in about {m} min', snowSoon: '🌨 <b>{p}</b>: snow will start in about {m} min', rainNow: '🌧 <b>{p}</b>: rain has started', snowNow: '🌨 <b>{p}</b>: snow has started',
    storm: '⛈ <b>{p}</b>: a thunderstorm within the hour — stay indoors', heat: '🥵 <b>{p}</b>: very hot — {t}, feels like {f}. Drink water, stay in the shade at midday', cold: '🥶 <b>{p}</b>: hard frost — {t}, feels like {f}. Dress warmly', wind: '💨 <b>{p}</b>: strong wind, up to {w} m/s',
    stormNear: '⚡ <b>{p}</b>: a thunderstorm ~20 km away ({d}) — it may reach you within the hour', colder: '🥶 <b>{p}</b>: much colder tomorrow — {b} by day instead of {a} today ({x})', warmer: '🌡 <b>{p}</b>: much warmer tomorrow — {b} by day instead of {a} today (+{x}°)',
    mud: '⚠️ <b>{p}</b>: heavy rain {d} — up to {mm} mm. In the mountains and foothills: danger of mudflows and rockfalls, do not stop near riverbeds', flood: '🌊 <b>{p}</b>: rivers are rising — the flow is {k} times the usual ({d}). Keep away from the banks', dirs: ['to the north', 'to the east', 'to the south', 'to the west'], tmw: 'tomorrow', tdy: 'today' } };
async function watchGet(env, chat) { if (!env.DB) return null; await db(env); return env.DB.prepare('SELECT * FROM watch WHERE chat_id = ?1').bind(chat).first(); }
async function watchSet(env, chat, f) {
  if (!env.DB) return; await db(env);
  const w = (await watchGet(env, chat)) || {}, n = { ...w, ...f };
  await env.DB.prepare('INSERT OR REPLACE INTO watch (chat_id, lat, lon, name, lang, on_, asked, st, checked) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)')
    .bind(chat, n.lat ?? null, n.lon ?? null, n.name ?? null, n.lang ?? null, n.on_ ?? 0, n.asked ?? null, n.st ?? '{}', n.checked ?? null).run();
}
// "where are you now?" — once a day at most; not after the person said no
const WQB = { ru: '🔔 Предупреждать о погоде у меня', uz: '🔔 Joyimdagi ob-havo haqida ogohlantirish', en: '🔔 Warn me about the weather here' };  // the button: rain soon, storm nearby, sharp change, mudflows, rivers
async function watchAsk(env, chat, lang, force) {
  const W = WX[lang] || WX.ru, w = await watchGet(env, chat);
  if (!force && w && (w.asked === todayTZ() || (w.on_ === 0 && w.asked))) return;
  await watchSet(env, chat, { asked: todayTZ(), lang });
  const kb = [[{ text: W.send, request_location: true }], ...(w && w.lat != null ? [[{ text: W.sameP + (w.name || '📍') }]] : []), [{ text: ((await getUser(env, chat).catch(() => null)) || {}).notif_on === 1 ? gx(lang).non : gx(lang).nbtn }]];
  return tg(env, 'sendMessage', { chat_id: chat, text: W.ask, parse_mode: 'HTML', reply_markup: { keyboard: kb, resize_keyboard: true, one_time_keyboard: true } });
}
async function watchTick(env) {
  if (!env.DB) return; await db(env);
  const rows = (await env.DB.prepare("SELECT * FROM watch WHERE on_ = 1 AND lat IS NOT NULL ORDER BY COALESCE(checked, '') LIMIT 10").all()).results;  // the posts of the channel and the groups come first; the weather watch takes what is left of the run's limit
  for (const w of rows) {
    const now = Date.now(); await env.DB.prepare('UPDATE watch SET checked = ?2 WHERE chat_id = ?1').bind(w.chat_id, new Date(now).toISOString()).run(); if (!(await canNotify(env, w.chat_id))) continue;
    // the place and four points 20 km around it (a storm nearby), with today's and tomorrow's day temperature and rain
    const la0 = +w.lat, lo0 = +w.lon, dl = 0.18, dk = 0.18 / Math.cos(la0 * Math.PI / 180), pts = [[la0, lo0], [la0 + dl, lo0], [la0, lo0 + dk], [la0 - dl, lo0], [la0, lo0 - dk]];
    const J = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${pts.map(q => q[0].toFixed(3)).join(',')}&longitude=${pts.map(q => q[1].toFixed(3)).join(',')}&current=temperature_2m,apparent_temperature,precipitation,rain,snowfall,weather_code,wind_gusts_10m&minutely_15=precipitation,snowfall,weather_code&forecast_minutely_15=6&daily=temperature_2m_max,precipitation_sum&forecast_days=3&wind_speed_unit=ms&timezone=auto`).then(r => r.ok ? r.json() : null).catch(() => null);
    const j = Array.isArray(J) ? J[0] : J, near = Array.isArray(J) ? J.slice(1) : [];
    if (!j || !j.current) continue;
    const hourL = new Date(now + (j.utc_offset_seconds || 0) * 1000).getUTCHours();
    if (hourL >= 23 || hourL < 7) continue;  // night: silence
    const st = JSON.parse(w.st || '{}'), c = j.current, m = j.minutely_15 || {}, lang = WX[w.lang] ? w.lang : 'ru', X = WX[lang], p = esc(w.name || X.here), day = todayTZ();
    const ago = k => now - (st[k] || 0), out = [];
    const snowy = (c.snowfall || 0) > 0 || (c.temperature_2m ?? 9) <= 0.5;
    const wetNow = (c.precipitation || 0) >= 0.1, soonI = (m.precipitation || []).slice(1, 5).findIndex(v => v >= 0.15);  // 15-min steps: within the hour
    if ((wetNow || soonI >= 0) && ago('rain') > 3 * 3600e3 && !st.wet) {
      out.push(wetNow ? (snowy ? X.snowNow : X.rainNow).replace('{p}', p) : (snowy ? X.snowSoon : X.rainSoon).replace('{p}', p).replace('{m}', String((soonI + 1) * 15)));
      st.rain = now;
    }
    st.wet = wetNow || soonI >= 0 ? 1 : (st.wet && ago('rain') < 2 * 3600e3 ? 1 : 0);  // dry again for a while: the next rain is news again
    const code = Math.max(c.weather_code || 0, ...(m.weather_code || []).slice(0, 4));
    if (code >= 95 && ago('storm') > 3 * 3600e3) { out.push(X.storm.replace('{p}', p)); st.storm = now; }
    else if (ago('storm') > 3 * 3600e3) {  // not here yet, but 20 km away
      const k = near.findIndex(q => Math.max((q.current || {}).weather_code || 0, ...(((q.minutely_15 || {}).weather_code) || []).slice(0, 2)) >= 95);
      if (k >= 0) { out.push(X.stormNear.replace('{p}', p).replace('{d}', X.dirs[k])); st.storm = now; }
    }
    const dd = j.daily || {}, tx = dd.temperature_2m_max || [], ps = dd.precipitation_sum || [];
    if (hourL >= 17 && st.chg !== day && tx.length > 1 && Math.abs(tx[1] - tx[0]) >= 8) {  // a sharp change tomorrow, told in the evening
      const fd = v => `${v > 0 ? '+' : ''}${Math.round(v)}°`, x = Math.round(tx[1] - tx[0]);
      out.push((x < 0 ? X.colder : X.warmer).replace('{p}', p).replace('{a}', fd(tx[0])).replace('{b}', fd(tx[1])).replace('{x}', x < 0 ? `${x}°` : String(x))); st.chg = day;
    }
    if ((j.elevation || 0) >= 800 && st.mud !== day) {  // mountains: heavy rain → mudflows
      const k = ps.slice(0, 2).findIndex(v => v >= 25);
      if (k >= 0) { out.push(X.mud.replace('{p}', p).replace('{d}', k ? X.tmw : X.tdy).replace('{mm}', String(Math.round(ps[k])))); st.mud = day; }
    }
    if (hourL >= 9 && st.flq !== day) {  // rivers (GloFAS, once a day): the next 5 days against the usual flow of this day
      st.flq = day;
      const F = await fetch(`https://flood-api.open-meteo.com/v1/flood?latitude=${la0.toFixed(3)}&longitude=${lo0.toFixed(3)}&daily=river_discharge,river_discharge_median&forecast_days=6`).then(r => r.ok ? r.json() : null).catch(() => null);
      const q = F && F.daily ? F.daily.river_discharge || [] : [], md = F && F.daily ? F.daily.river_discharge_median || [] : [];
      let bi = -1, bk = 0; q.forEach((v, i) => { const k = md[i] > 0 ? v / md[i] : 0; if (v >= 20 && k > bk) { bk = k; bi = i; } });
      if (bk >= 2.5 && ago('flood') > 3 * 864e5) { const dt_ = F.daily.time[bi]; out.push(X.flood.replace('{p}', p).replace('{k}', bk.toFixed(1).replace(/\.0$/, '')).replace('{d}', `${dt_.slice(8, 10)}.${dt_.slice(5, 7)}`)); st.flood = now; }
    }
    const t = c.temperature_2m, f = c.apparent_temperature, ft = v => `${v > 0 ? '+' : ''}${Math.round(v)}°`;
    if ((t >= 38 || f >= 40) && st.heat !== day) { out.push(X.heat.replace('{p}', p).replace('{t}', ft(t)).replace('{f}', ft(f))); st.heat = day; }
    if ((t <= -15 || f <= -20) && st.cold !== day) { out.push(X.cold.replace('{p}', p).replace('{t}', ft(t)).replace('{f}', ft(f))); st.cold = day; }
    if ((c.wind_gusts_10m || 0) >= 15 && ago('wind') > 6 * 3600e3) { out.push(X.wind.replace('{p}', p).replace('{w}', String(Math.round(c.wind_gusts_10m)))); st.wind = now; }
    await env.DB.prepare('UPDATE watch SET st = ?2 WHERE chat_id = ?1').bind(w.chat_id, JSON.stringify(st)).run();
    if (!out.length) continue;  // normal weather: nothing
    const r = await tg(env, 'sendMessage', { chat_id: w.chat_id, text: out.join('\n\n'), parse_mode: 'HTML' });
    if (!r.ok && /blocked|deactivated|chat not found/i.test(r.description || '')) await env.DB.prepare('UPDATE watch SET on_ = 0 WHERE chat_id = ?1').bind(w.chat_id).run();
  }
}

/* ---------- automatic sending of one section at the hour the person picked (⏰) ---------- */
const NX_ = {
  ru: { btn: '⏰ Присылать автоматически', ask: '⏰ Во сколько присылать «{s}»? Время — по Ташкенту.', weekly: ' (по понедельникам)', off: '🔕 Не присылать', on: '✅ «{s}» будет приходить каждый день в {h}.', onW: '✅ «{s}» будет приходить по понедельникам в {h}.', offT: '🔕 «{s}» больше не присылаю.', list: '⏰ <b>Мои уведомления</b>', none: 'Пока ничего не приходит автоматически. Нажмите раздел ниже и выберите время:', at: 'в', edit: 'Нажмите раздел, чтобы поменять время или выключить:', daily: '🔔 Прогноз каждое утро — включается кнопкой «🔔 Прогноз каждое утро»' },
  uz: { btn: '⏰ Avtomatik yuborish', ask: '⏰ «{s}» soat nechada kelsin? Vaqt — Toshkent bo‘yicha.', weekly: ' (dushanba kunlari)', off: '🔕 Yubormaslik', on: '✅ «{s}» har kuni soat {h} da keladi.', onW: '✅ «{s}» har dushanba soat {h} da keladi.', offT: '🔕 «{s}» endi yuborilmaydi.', list: '⏰ <b>Bildirishnomalarim</b>', none: 'Hozircha hech narsa avtomatik kelmaydi. Quyidagi bo‘limni bosing va vaqtni tanlang:', at: 'soat', edit: 'Vaqtni o‘zgartirish yoki o‘chirish uchun bo‘limni bosing:', daily: '🔔 Har tongi prognoz — «🔔 Har tongi prognoz» tugmasi bilan yoqiladi' },
  en: { btn: '⏰ Send automatically', ask: '⏰ At what time should «{s}» come? Time — Tashkent time.', weekly: ' (on Mondays)', off: '🔕 Do not send', on: '✅ «{s}» will come every day at {h}.', onW: '✅ «{s}» will come every Monday at {h}.', offT: '🔕 «{s}» will no longer be sent.', list: '⏰ <b>My notifications</b>', none: 'Nothing comes automatically now. Choose a section below and set the time:', at: 'at', edit: 'Tap a section to change its time or turn it off:', daily: '🔔 Forecast every morning — turned on with the «🔔 Forecast every morning» button' } };
const NSEC = ['days', 'fog', 'brief', 'dyn', 'hourly', 'mtn', 'air'];  // days: the 15-day forecast of the person's own place (the picture) at the chosen hour  // sections that can come by themselves (the 15 days already have 🔔 Прогноз каждое утро)
const NWEEKLY = { outlook: true, dyn: true };  // «📊 against last year» on Mondays: the summary and the Excel report                   // the weeks and months change slowly: once a week is enough
const secName = (sec, lang) => ((RKL[lang] || RKL.ru)[sec] || sec).replace(/^\S+\s/, '');
const notifBtn = (lang, sec) => ({ text: (NX_[lang] || NX_.ru).btn, callback_data: `NS:${lang}:${sec}` });
async function notifGet(env, chat, sec) { if (!env.DB) return null; await db(env); return env.DB.prepare('SELECT * FROM notif WHERE chat_id = ?1 AND sec = ?2').bind(chat, sec).first(); }
async function notifAsk(env, chat, lang, sec) {
  const N = NX_[lang] || NX_.ru, cur = await notifGet(env, chat, sec), hrs = HOURS;
  const rows = [hrs.slice(0, 5), hrs.slice(5)].map(r => r.map(h => ({ text: `${cur && cur.hour === h ? '✅ ' : ''}${hh(h)}`, callback_data: `NT:${lang}:${sec}:${h}` })));
  if (cur) rows.push([{ text: N.off, callback_data: `NO:${lang}:${sec}` }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: N.ask.replace('{s}', secName(sec, lang)) + (NWEEKLY[sec] ? N.weekly : ''), reply_markup: { inline_keyboard: rows } });
}
async function notifSet(env, chat, lang, sec, hour, msgId) {
  const N = NX_[lang] || NX_.ru, now = new Date(Date.now() + TZ * 3600e3), u = chat > 0 ? await getUser(env, chat) : { region: regionsOf(await sub(env, chat))[0] };
  // an hour already past today: the first one comes tomorrow
  const last = hour <= now.getUTCHours() ? todayTZ() : '';
  await env.DB.prepare('INSERT INTO notif (chat_id, sec, hour, lang, region, last_day, added) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7) ON CONFLICT(chat_id, sec) DO UPDATE SET hour = ?3, lang = ?4, region = ?5, last_day = ?6')
    .bind(chat, sec, hour, lang, (u && u.region) || 'UZ', last, new Date().toISOString()).run();
  const text = (NWEEKLY[sec] ? N.onW : N.on).replace('{s}', secName(sec, lang)).replace('{h}', hh(hour));
  if (chat < 0) { if (msgId) await tg(env, 'deleteMessage', { chat_id: chat, message_id: msgId }); return groupNotif(env, chat, lang, null, text); }  // a group: back to its menu
  return msgId ? tg(env, 'editMessageText', { chat_id: chat, message_id: msgId, text }) : tg(env, 'sendMessage', { chat_id: chat, text });
}
async function notifList(env, chat, lang) {
  const N = NX_[lang] || NX_.ru; if (!env.DB) return; await db(env);
  const rows = (await env.DB.prepare('SELECT * FROM notif WHERE chat_id = ?1').bind(chat).all()).results, by = Object.fromEntries(rows.map(r => [r.sec, r]));
  const d = await sub(env, chat), lines = [N.list, ''];
  for (const sec of NSEC) if (by[sec]) lines.push(`✅ ${secName(sec, lang)} — ${N.at} ${hh(by[sec].hour)}${NWEEKLY[sec] ? N.weekly : ''}`);
  if (d) lines.push(`✅ ${secName('daily', lang)} — ${N.at} ${hh(d.post_hour ?? POST_HOUR)}`);
  lines.push('', rows.length || d ? N.edit : N.none);
  const kb = NSEC.map(sec => [{ text: `${by[sec] ? '✅' : '➕'} ${(RKL[lang] || RKL.ru)[sec]}${by[sec] ? ` · ${hh(by[sec].hour)}` : ''}`, callback_data: `NS:${lang}:${sec}` }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: lines.join('\n') + (d ? '' : `\n\n<i>${N.daily}</i>`), parse_mode: 'HTML', reply_markup: { inline_keyboard: kb } });
}
// a group or channel: one message with every section that can come by itself, its hour, and "turn everything on / off"
const GNX = {
  ru: { head: '⏰ <b>Что присылать в этот чат</b>', main: '🗓 Ежедневный прогноз (главный пост) — в {h}, страны: {c}. Изменить: /settings', snow: '❄️ Сигнал о снеге в горах', tip: 'Нажмите раздел, чтобы выбрать время или выключить. Время — по Ташкенту. Менять могут только администраторы.', all: '✅ Включить всё', allOff: '🔕 Выключить всё', allOn: '✅ Включено всё: разделы будут приходить в {h} (недели и месяцы — по понедельникам).', offAll: '🔕 Дополнительные разделы выключены. Ежедневный прогноз остаётся.' },
  uz: { head: '⏰ <b>Bu chatga nima yuborilsin</b>', main: '🗓 Kunlik prognoz (asosiy post) — soat {h}, davlatlar: {c}. O‘zgartirish: /sozla', snow: '❄️ Tog‘larda qor haqida xabar', tip: 'Vaqtni tanlash yoki o‘chirish uchun bo‘limni bosing. Vaqt — Toshkent bo‘yicha. Faqat adminlar o‘zgartira oladi.', all: '✅ Hammasini yoqish', allOff: '🔕 Hammasini o‘chirish', allOn: '✅ Hammasi yoqildi: bo‘limlar soat {h} da keladi (haftalar va oylar — dushanba kunlari).', offAll: '🔕 Qo‘shimcha bo‘limlar o‘chirildi. Kunlik prognoz qoladi.' },
  en: { head: '⏰ <b>What to send to this chat</b>', main: '🗓 Daily forecast (the main post) — at {h}, countries: {c}. To change: /settings', snow: '❄️ Snow alerts in the mountains', tip: 'Tap a section to choose its time or turn it off. Time — Tashkent time. Only admins can change it.', all: '✅ Turn all on', allOff: '🔕 Turn all off', allOn: '✅ All on: the sections will come at {h} (weeks and months — on Mondays).', offAll: '🔕 The extra sections are off. The daily forecast goes on.' } };
async function groupNotif(env, chat, lang, msgId, note) {
  if (!env.DB) return; await db(env);
  const G = GNX[lang] || GNX.ru, s0 = await sub(env, chat), regs = regionsOf(s0), uz = !regs.length || regs.includes('UZ');
  const rows = (await env.DB.prepare('SELECT * FROM notif WHERE chat_id = ?1').bind(chat).all()).results, by = Object.fromEntries(rows.map(r => [r.sec, r]));
  const snow = await mtnSub(env, chat), secs = NSEC.filter(x => uz || !['outlook', 'mtn', 'dyn'].includes(x));  // weeks/months and the mountains are about Uzbekistan
  const text = [...(note ? [note, ''] : []), G.head, '', G.main.replace('{h}', hh(s0 && s0.post_hour != null ? s0.post_hour : POST_HOUR)).replace('{c}', (regs.length ? regs : ['UZ']).map(r => `${FLAG[r] || ''} ${NAMES[r] ? NAMES[r][lang] : r}`).join(', ')), '', G.tip].join('\n');
  const kb = [...secs.map(sec => [{ text: `${by[sec] ? '✅' : '➕'} ${(RKL[lang] || RKL.ru)[sec]}${by[sec] ? ` · ${hh(by[sec].hour)}` : ''}`, callback_data: `NS:${lang}:${sec}` }]),
    ...(uz ? [[{ text: `${snow ? '✅' : '➕'} ${G.snow}`, callback_data: `WS:${lang}` }]] : []),
    [{ text: G.all, callback_data: `WA:${lang}` }, { text: G.allOff, callback_data: `WX:${lang}` }]];
  const body = { chat_id: chat, text, parse_mode: 'HTML', reply_markup: { inline_keyboard: kb } };
  if (msgId) { const r = await tg(env, 'editMessageText', { ...body, message_id: msgId }); if (r.ok || /not modified/.test(r.description || '')) return r; }
  return tg(env, 'sendMessage', body);
}
async function groupAll(env, chat, lang, on) {  // every section at the group's post hour (and the snow signal), or all of them off
  const s0 = await sub(env, chat), h = s0 && s0.post_hour != null ? s0.post_hour : POST_HOUR, regs = regionsOf(s0), uz = !regs.length || regs.includes('UZ');
  if (!on) { await env.DB.prepare('DELETE FROM notif WHERE chat_id = ?1').bind(chat).run(); await env.DB.prepare('DELETE FROM mtn WHERE chat_id = ?1').bind(chat).run(); return; }
  const last = h <= new Date(Date.now() + TZ * 3600e3).getUTCHours() ? todayTZ() : '';
  for (const sec of NSEC.filter(x => uz || !['outlook', 'mtn', 'dyn'].includes(x)))
    await env.DB.prepare('INSERT INTO notif (chat_id, sec, hour, lang, region, last_day, added) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7) ON CONFLICT(chat_id, sec) DO UPDATE SET hour = ?3, lang = ?4, region = ?5')
      .bind(chat, sec, h, lang, regs[0] || 'UZ', last, new Date().toISOString()).run();
  if (uz) await env.DB.prepare('INSERT OR REPLACE INTO mtn (chat_id, lang, ver, added) VALUES (?1, ?2, ?3, ?4)').bind(chat, lang, (await kv(env, 'mtn_ver')) || '', new Date().toISOString()).run();
}

// each cron run: the sections that are due now (a few per run: videos and pictures take time)
async function notifTick(env, small = false, chanOnly = false) {  // chanOnly: only the channel's sections (run every 20 minutes, so they go on time)
  if (!env.DB) return; await db(env);
  const now = new Date(Date.now() + TZ * 3600e3), day = todayTZ(), hour = now.getUTCHours(), monday = now.getUTCDay() === 1;
  if (!(await kv(env, 'brief_mig'))) {  // once: everyone who gets the morning 🧭 also gets the ☀️ briefing at 07:00 (from tomorrow; it can be turned off)
    await env.DB.prepare("INSERT OR IGNORE INTO notif (chat_id, sec, hour, lang, region, last_day, added) SELECT chat_id, 'brief', 7, lang, region, ?1, ?2 FROM notif WHERE sec = 'traj'").bind(day, new Date().toISOString()).run();
    await setKv(env, 'brief_mig', day);
  }
  if (!(await kv(env, 'chan_short730'))) { await env.DB.prepare("DELETE FROM notif WHERE chat_id = ?1 AND sec = 'x_short'").bind(CHAN).run(); await setKv(env, 'chan_short730', day); }  // the short now goes at 07:30 (chanShortTick)
  if (!(await kv(env, 'chan_brief7'))) { await env.DB.prepare("UPDATE notif SET hour = 7 WHERE chat_id = ?1 AND sec = 'brief'").bind(CHAN).run(); await setKv(env, 'chan_brief7', day); }  // the channel's morning briefing was set to 20:00 by mistake
  if (!(await kv(env, 'chan_air_old'))) { await env.DB.prepare("DELETE FROM notif WHERE chat_id = ?1 AND sec = 'air'").bind(CHAN).run(); await setKv(env, 'chan_air_old', day); }  // the channel's air post is now the card at 11:00 (chanAir)
  if (!(await kv(env, 'drop_old_secs'))) { await env.DB.prepare("DELETE FROM notif WHERE sec IN ('traj', 'outlook')").run(); await setKv(env, 'drop_old_secs', day); }  // 🧭 and 📅 maps were removed
  await env.DB.prepare("UPDATE notif SET last_day = ?1 WHERE chat_id = ?2 AND region IN ('world', 'EU', 'AS') AND COALESCE(last_day, '') <> ?1").bind(day, CHAN).run().catch(() => {});   // 21.12.2026 (the owner): the world, Europe and Asia 15-day albums no longer go to the channel (marked as sent, never sent)
  let due = (await env.DB.prepare(chanOnly ? "SELECT * FROM notif WHERE chat_id = ?3 AND hour <= ?1 AND COALESCE(last_day, '') <> ?2 ORDER BY hour LIMIT 4"
    : "SELECT * FROM notif WHERE hour <= ?1 AND COALESCE(last_day, '') <> ?2 ORDER BY CASE WHEN chat_id = ?3 THEN 0 ELSE 1 END, hour LIMIT 30").bind(hour, day, CHAN).all()).results;  // the channel first
  if (due.some(n => n.sec !== 'air')) { const F = await siteFresh(env); if (!F.fresh) due = due.filter(n => n.sec === 'air' || hour - n.hour >= HOLD_MAX_H); }
  // a light section (one video each: 🧭) lets more people through in one run; the others stay at 6
  let heavy = 0, done = 0, br = 0;
  due = due.filter(n => n.chat_id === CHAN || (n.sec === 'traj' ? done++ < (small ? 5 : 12) : n.sec === 'brief' ? br++ < (small ? 3 : 7) : heavy++ < (small ? 2 : 6)));  // the channel is never held back by the caps  // each send costs 2–3 of the 50 requests a run may make
  for (const n of due) {
    await env.DB.prepare('UPDATE notif SET last_day = ?3 WHERE chat_id = ?1 AND sec = ?2').bind(n.chat_id, n.sec, day).run(); if (!(await canNotify(env, n.chat_id))) continue;
    if (NWEEKLY[n.sec] && !monday) continue;
    const lang = RKL[n.lang] ? n.lang : 'ru', rid = NAMES[n.region] ? n.region : 'UZ';  // (groups: saved from their settings)
    let r = null;
    try {
      if (n.sec === 'days') {  // the 15-day forecast of the saved place (a group: its country's capital)
        const uu = n.chat_id > 0 ? await getUser(env, n.chat_id) : null, C = !(uu && uu.place) ? ((await cities(env, rid, lang)) || (await cities(env, rid, 'ru'))) : null, c0 = C && C.cities.find(c => c.lat != null);
        const pl = uu && uu.place ? JSON.parse(uu.place) : c0 ? [c0.lat, c0.lon] : [41.311, 69.279];
        r = await pointForecast(env, n.chat_id, lang, +pl[0], +pl[1], await nearestPlace(env, +pl[0], +pl[1], 8), null);
      } else if (n.sec === 'fog') r = await sendFog(env, n.chat_id, lang, rid, true);
      else if (n.sec === 'brief') r = await sendBrief(env, n.chat_id, lang, rid);
      else if (n.sec === 'dyn') { r = await sendDyn(env, n.chat_id, lang); await sendDynXlsx(env, n.chat_id, lang, 'pdf'); await sendDynXlsx(env, n.chat_id, lang); }
      else if (n.sec === 'hourly') r = await sendHourly(env, n.chat_id, lang, rid);
      else if (n.sec === 'outlook') r = await sendOutlookPart(env, n.chat_id, lang, 'w1');
      else if (n.sec === 'mtn') r = await sendMountains(env, n.chat_id, lang);
      else if (n.sec === 'cam' || n.sec === 'cam2') r = await sendCam(env, n.chat_id, lang);
      else if (n.sec.startsWith('x_')) r = await sendExtra(env, n.chat_id, lang, n.sec.slice(2), true);
      else if (n.sec === 'air') r = await sendAir(env, n.chat_id, lang, rid);
      else if (n.sec === 'traj') r = await sendTrajLite(env, n.chat_id, lang, TRJ.has(rid) ? rid : 'UZ');
    } catch (e) {
      console.log('notif', n.sec, e && e.stack);
      if (/subrequests/i.test(String(e && e.message))) {  // out of this run's budget: not sent, so the next run tries again
        await env.DB.prepare('UPDATE notif SET last_day = NULL WHERE chat_id = ?1 AND sec = ?2').bind(n.chat_id, n.sec).run().catch(() => {});
        break;
      }
    }
    if (r && !r.ok && /blocked|deactivated|chat not found|kicked|not a member|was deleted|not enough rights/i.test(r.description || '')) await env.DB.prepare('DELETE FROM notif WHERE chat_id = ?1').bind(n.chat_id).run();
  }
}

/* ---------- the air today: dust and air quality hour by hour at the person's place (CAMS via Open-Meteo) ---------- */
const AQX = {
  ru: { title: '🌫 <b>Воздух сегодня</b>', now: 'Сейчас', max: 'Хуже всего сегодня', hours: 'По часам (индекс AQI)', pm: 'PM10 {a} · PM2.5 {b} мкг/м³', dust: 'пыль {d} мкг/м³',
    bands: ['хорошо', 'умеренно', 'вредно для чувствительных', 'вредно', 'очень вредно', 'опасно'],
    tips: ['', '', '🙂 Людям с астмой и детям лучше меньше быть на улице', '😷 Сократите время на улице, закройте окна', '😷 Маска N95, без нужды не выходите', '⛔ Оставайтесь дома, закройте окна'],
    src: 'Прогноз CAMS (ECMWF Copernicus) · Open-Meteo', none: 'Не удалось получить данные о воздухе, попробуйте позже.', map: 'Карта пыли по Узбекистану' },
  uz: { title: '🌫 <b>Bugungi havo sifati</b>', now: 'Hozir', max: 'Bugun eng yomoni', hours: 'Soatma-soat (AQI indeksi)', pm: 'PM10 {a} · PM2.5 {b} mkg/m³', dust: 'chang {d} mkg/m³',
    bands: ['yaxshi', 'o‘rtacha', 'sezgirlar uchun zararli', 'zararli', 'juda zararli', 'xavfli'],
    tips: ['', '', '🙂 Astmasi borlar va bolalar ko‘chada kamroq bo‘lgani yaxshi', '😷 Ko‘chada kamroq bo‘ling, derazalarni yoping', '😷 N95 niqob, keraksiz chiqmang', '⛔ Uyda qoling, derazalarni yoping'],
    src: 'CAMS prognozi (ECMWF Copernicus) · Open-Meteo', none: 'Havo ma’lumotlarini olib bo‘lmadi, keyinroq urinib ko‘ring.', map: 'O‘zbekiston bo‘yicha chang xaritasi' },
  en: { title: '🌫 <b>Air quality today</b>', now: 'Now', max: 'Worst today', hours: 'By the hour (AQI)', pm: 'PM10 {a} · PM2.5 {b} µg/m³', dust: 'dust {d} µg/m³',
    bands: ['good', 'moderate', 'unhealthy for sensitive groups', 'unhealthy', 'very unhealthy', 'hazardous'],
    tips: ['', '', '🙂 People with asthma and children should stay outside less', '😷 Stay outside less, close the windows', '😷 N95 mask, do not go out without need', '⛔ Stay at home, close the windows'],
    src: 'CAMS forecast (ECMWF Copernicus) · Open-Meteo', none: 'Could not get the air data, try again later.', map: 'Dust map of Uzbekistan' } };
const aqBand = v => v == null ? 0 : v <= 50 ? 0 : v <= 100 ? 1 : v <= 150 ? 2 : v <= 200 ? 3 : v <= 300 ? 4 : 5;
const AQ_DOT = ['🟢', '🟡', '🟠', '🔴', '🟣', '🟤'];
async function airTri(env, lat, lon, name, limit = 820) {  // the air of a place as ONE text in uz / ru / en: AQI and level, PM2.5, PM10, the advice, the time of the data
  const j = await fetch(`https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&hourly=us_aqi,pm10,pm2_5,dust&current=us_aqi,pm10,pm2_5,dust&timezone=auto&forecast_days=1`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!j || !j.hourly) return null;
  const Hh = j.hourly, c = j.current || {}, r0 = v => v == null ? '—' : Math.round(v), b = aqBand(c.us_aqi);
  let mi = 0; Hh.us_aqi.forEach((v, i) => { if (v != null && v > (Hh.us_aqi[mi] ?? -1)) mi = i; });
  const bm = aqBand(Hh.us_aqi[mi]), worst = Math.max(b, bm), mx = `↑ ${r0(Hh.us_aqi[mi])} · ${Hh.time[mi].slice(11, 16)}`;
  // ONE message, the three languages one after another: the place, AQI and the level, PM2.5 and PM10, the advice, the time of the data
  const blk = (L, flag, long) => { const Y = AQX[L] || AQX.ru, tip = (Y.tips[worst] || '').trim();
    return `${AQ_DOT[b]} AQI <b>${r0(c.us_aqi)}</b> — ${Y.bands[b]}\n   PM2.5 <b>${r0(c.pm2_5)}</b> · PM10 <b>${r0(c.pm10)}</b> ${L === 'ru' ? 'мкг/м³' : L === 'uz' ? 'mkg/m³' : 'µg/m³'} · ${mx}${tip ? `\n   ${long ? tip : [...tip].slice(0, 60).join('')}` : ''}`; };
  const mk = long => `🌫 <b>Havo sifati · Качество воздуха · Air quality</b>\n📍 <b>${esc(name)}</b>\n\n${blk('uz', '', long)}\n\n${blk('ru', '', long)}\n\n${blk('en', '', long)}\n\n🟢 ≤50 · 🟡 ≤100 · 🟠 ≤150 · 🔴 ≤200 · 🟣 ≤300 · 🟤 >300\n🕒 ${esc((c.time || '').replace('T', ' '))} · CAMS (Copernicus, ECMWF)`;
  let text = mk(true); if (text.replace(/<[^>]+>/g, '').length > limit) text = mk(false);
  return text;
}
async function sendAir(env, chat, lang, rid) {
  const X = AQX[lang] || AQX.ru, u = chat > 0 ? await getUser(env, chat) : null, pl = u && u.place ? JSON.parse(u.place) : null;
  let lat, lon, name;
  if (pl) { lat = +pl[0]; lon = +pl[1]; const np = await nearestPlace(env, lat, lon); name = np ? pname(np, lang) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`; }
  else { const C = (await cities(env, rid, lang)) || (await cities(env, rid, 'ru')), c = C && C.cities.find(c => c.lat != null);
    if (c) { lat = c.lat; lon = c.lon; name = c.name; } else { lat = 41.31; lon = 69.28; name = 'Toshkent'; } }
  const text = await airTri(env, lat, lon, name);
  if (!text) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, ...(chat > 0 ? { reply_markup: { inline_keyboard: [[notifBtn(lang, 'air')]] } } : {}) });
  const kb = chat > 0 ? { inline_keyboard: [[notifBtn(lang, 'air')]] } : undefined;
  if (rid === 'UZ') {  // in Uzbekistan the same message carries the card of the day (branch air): one post, never a second message
    const ab = await ghApi(env, 'branches/air').then(r => r.ok ? r.json() : null).catch(() => null);
    if (ab && ab.commit) {
      // the video: the official index of Uzhydromet by town, then the 24-hour forecast (tools/air_video.py); the old card is the fallback
      const raw = f => `https://raw.githubusercontent.com/${REPO}/${ab.commit.sha}/${f}`, L = lang === 'ru' || lang === 'en' ? 'ru' : 'uz';
      const ST = await fetch(raw('stations.json')).then(r => r.ok ? r.json() : null).catch(() => null), T = ST ? (ST.regions || ST.towns || []).filter(t => t.iza != null) : [];
      const IZ = { uz: ['🏭 <b>O‘zgidromet o‘lchovlari (IZA)</b>', 'eng yuqori', 'past', 'ko‘tarilgan', 'yuqori', 'juda yuqori', 'Manba: O‘zgidromet'], ru: ['🏭 <b>Измерения Узгидромета (ИЗА)</b>', 'выше всего', 'низкий', 'повышенный', 'высокий', 'очень высокий', 'Источник: Узгидромет'] }[L];
      const lvl = v => v < 5 ? IZ[2] : v < 7 ? IZ[3] : v < 14 ? IZ[4] : IZ[5], f1 = v => (L === 'ru' ? v.toFixed(1).replace('.', ',') : v.toFixed(1));
      const tash = T.find(t => /^(г\. )?Ташкент$/.test(t.ru)), iza = T.length ? [IZ[0], `${IZ[1]}: ${T.slice(0, 3).map(t => `${esc(t[L])} ${f1(t.iza)}`).join(', ')} — ${lvl(T[0].iza)}`, ...(tash ? [`${esc(tash[L])}: ${f1(tash.iza)} — ${lvl(tash.iza)}`] : []), `<i>${IZ[6]}</i>`].join('\n') : '';
      const cap = [text, iza].filter(Boolean).join('\n\n'), fit = cap.replace(/<[^>]+>/g, '').length <= 1000;
      await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
      const v = await tg(env, 'sendVideo', { chat_id: chat, video: raw(`aqi_${L}.mp4?v=${Date.parse(ab.commit.commit.committer.date)}`), supports_streaming: true, width: 1920, height: 1080, ...(fit ? { caption: cap, parse_mode: 'HTML', ...(kb ? { reply_markup: kb } : {}) } : {}) });
      if (v.ok) { if (!fit) await tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', ...(kb ? { reply_markup: kb } : {}) }); return v; }
      await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
      const r = await tg(env, 'sendPhoto', { chat_id: chat, photo: `${raw('air_card_tri.png')}?v=${Date.parse(ab.commit.commit.committer.date)}`, caption: text, parse_mode: 'HTML', ...(kb ? { reply_markup: kb } : {}) });
      if (r.ok) return r;
    }
  }
  return tg(env, 'sendMessage', { chat_id: chat, text, parse_mode: 'HTML', ...(kb ? { reply_markup: kb } : {}) });
}

/* ---------- mountains of Uzbekistan: fresh snow and good days for a trip (site/prob/mountains.json, prob/mountains.py) ---------- */
const MTX = {
  ru: { title: '🏔 <b>Горы Узбекистана: снег и поездки</b>', rain: '🌧 Дождь', mm: 'мм', m: 'м', snow: '❄️ Ожидается снег', noSnow: '❄️ Снегопадов в ближайшие 16 дней не видно', cm: 'см', cover: '⛄ Снег лежит', go: '🥾 Когда ехать', noGo: '🥾 Хороших дней для поездки пока не видно', after: '👉 После снега лучше всего', wind: 'ветер до', ms: 'м/с',
    foot: 'Прогноз на 16 дней с поправкой на высоту · ECMWF, DWD, NOAA (Open-Meteo). Снегопад — от 2 см за сутки; хороший день — сухо, солнечно, без сильного ветра.', sub: '🔔 Сигнал о снеге в горах', unsub: '🔕 Выключить сигнал о снеге', on: '🔔 Сигнал включён: напишу, как только в горах ожидается снег, и подскажу, в какой день лучше ехать.', off: '🔕 Сигнал о снеге выключен.', alert: '❄️ <b>В горах ожидается снег!</b>', fresh: (n, cm) => `ожидается ~${n} ${cm} снега`, all: '🏔 Все горы', none: 'Данные по горам ещё готовятся, попробуйте чуть позже.' },
  uz: { title: '🏔 <b>O‘zbekiston tog‘lari: qor va sayohat</b>', rain: '🌧 Yomg‘ir', mm: 'mm', m: 'm', snow: '❄️ Qor kutilmoqda', noSnow: '❄️ Yaqin 16 kunda qor yog‘ishi kutilmayapti', cm: 'sm', cover: '⛄ Qor qoplami', go: '🥾 Qachon borish kerak', noGo: '🥾 Hozircha sayohat uchun yaxshi kun ko‘rinmayapti', after: '👉 Qordan keyin eng yaxshi kun', wind: 'shamol', ms: 'm/s',
    foot: '16 kunlik prognoz, balandlikka moslangan · ECMWF, DWD, NOAA (Open-Meteo). Qor yog‘ishi — sutkada 2 sm dan; yaxshi kun — quruq, quyoshli, kuchli shamolsiz.', sub: '🔔 Tog‘da qor haqida xabar', unsub: '🔕 Qor xabarini o‘chirish', on: '🔔 Xabar yoqildi: tog‘larda qor kutilishi bilan yozaman va qaysi kuni borish yaxshiligini aytaman.', off: '🔕 Qor xabari o‘chirildi.', alert: '❄️ <b>Tog‘larda qor kutilmoqda!</b>', fresh: (n, cm) => `~${n} ${cm} qor kutilmoqda`, all: '🏔 Barcha tog‘lar', none: 'Tog‘lar ma’lumoti hali tayyorlanmoqda, birozdan keyin urinib ko‘ring.' },
  en: { title: '🏔 <b>Mountains of Uzbekistan: snow and trips</b>', rain: '🌧 Rain', mm: 'mm', m: 'm', snow: '❄️ Snow expected', noSnow: '❄️ No snowfall in sight in the next 16 days', cm: 'cm', cover: '⛄ Snow cover', go: '🥾 When to go', noGo: '🥾 No good day for a trip in sight yet', after: '👉 The best day after the snow', wind: 'wind', ms: 'm/s',
    foot: 'A 16-day forecast corrected for height · ECMWF, DWD, NOAA (Open-Meteo). Snowfall — from 2 cm a day; a good day — dry, sunny, no hard wind.', sub: '🔔 Snow alerts in the mountains', unsub: '🔕 Turn snow alerts off', on: '🔔 Alerts on: I will write when snow is expected in the mountains and say which day is good to go.', off: '🔕 Snow alerts are off.', alert: '❄️ <b>Snow expected in the mountains!</b>', fresh: (n, cm) => `~${n} ${cm} of snow expected`, all: '🏔 All mountains', none: 'The mountains’ data is being prepared, try again a little later.' },
};
const wIcon = c => c == null ? '' : c <= 1 ? '☀️' : c === 2 ? '🌤' : c === 3 ? '☁️' : c <= 48 ? '🌫' : c <= 67 ? '🌧' : c <= 77 ? '🌨' : c <= 82 ? '🌦' : c <= 86 ? '🌨' : '⛈';
const sgn = t => `${t > 0 ? '+' : t < 0 ? '−' : ''}${Math.abs(Math.round(t))}°`;
async function mountainsData(env) {
  const r = await fetch(`${base(env)}/prob/mountains.json?t=${Date.now()}`, { cf: { cacheTtl: 0 } });
  return r.ok ? r.json().catch(() => null) : null;
}
const dayW = (d, lang) => { const X = MTX[lang] || MTX.ru; return `${dayLabel(d.d, lang)} ${wIcon(d.code)} ${sgn(d.tmin)}…${sgn(d.tmax)}, ${X.wind} ${Math.round(d.gust)} ${X.ms}`; };
// the first good day after a snow day (the same three days), for "when to go and see the snow"
const afterSnow = (sp, d) => sp.days.find(x => x.d > d && x.good > 0 && (new Date(x.d) - new Date(d)) <= 3 * 864e5);
async function mtnSub(env, chat) { if (!env.DB) return null; await db(env); return env.DB.prepare('SELECT * FROM mtn WHERE chat_id = ?1').bind(chat).first(); }
const MTA = { ru: { pick: 'Выберите место — расскажу про снег и лучшие дни:', all: '📋 Все горы текстом' },
              uz: { pick: 'Joyni tanlang — qor va eng yaxshi kunlarni aytaman:', all: '📋 Barcha tog‘lar matnda' },
              en: { pick: 'Choose a place — I will tell you about the snow and the best days:', all: '📋 All mountains as text' } };
function mtnBrief(M, L) {  // one line per resort: the next fresh snow (day, cm) and the snow cover now
  const today = todayTZ(), X = { uz: { s: 'qor', no: 'yangi qor kutilmaydi', c: 'qoplam', cm: 'sm', m: 'm' }, ru: { s: 'снег', no: 'свежего снега не ожидается', c: 'покров', cm: 'см', m: 'м' }, en: { s: 'snow', no: 'no fresh snow expected', c: 'snow cover', cm: 'cm', m: 'm' } }[L];
  return M.spots.map(sp => { const days = sp.days.filter(d => d.d >= today), sn = days.filter(d => d.sn >= (M.snow_cm || 2)).slice(0, 2), dep = days[0] && days[0].depth >= 1 ? `, ${X.c} ~${days[0].depth} ${X.cm}` : '';
    return `⛰ <b>${esc(sp.name[L] || sp.name.ru)}</b> (${sp.elev} ${X.m}): ${sn.length ? sn.map(d => `${X.s} ~${Math.round(d.sn)} ${X.cm} — ${dayLabel(d.d, L)}`).join('; ') : X.no}${dep}`; }).join('\n');
}
function mtnBi(M, L = 'uz') {  // the conclusion first, then two short lines per resort (the numbers once, dates dd.mm), one language
  const today = todayTZ(), dd = d => `${d.slice(8, 10)}.${d.slice(5, 7)}`, lim = M.snow_cm || 2, out = [], X = { uz: ['Eng ko‘p qor', 'Yaqin kunlarda yangi qor yo‘q', 'sm', 'm'], ru: ['Больше всего снега', 'Свежего снега в ближайшие дни нет', 'см', 'м'], en: ['Most snow', 'No fresh snow in the coming days', 'cm', 'm'] }[L];
  const nm = sp => sp.name[L] || sp.name.uz || sp.name.ru;
  const S = M.spots.map(sp => { const days = sp.days.filter(d => d.d >= today); return { sp, sn: days.filter(d => d.sn >= lim).slice(0, 3), dep: days[0] && days[0].depth >= 1 ? days[0].depth : 0 }; });
  const top = S.flatMap(x => x.sn.map(d => ({ n: nm(x.sp), cm: Math.round(d.sn), d: d.d }))).sort((a, b) => b.cm - a.cm || (a.d < b.d ? -1 : 1));
  if (top.length) out.push(`❄️ <b>${X[0]}:</b> ${esc([...new Set(top.filter(t => t.cm === top[0].cm && t.d === top[0].d).map(t => t.n))].join(', '))} — ~${top[0].cm} ${X[2]}, ${dd(top[0].d)}`);
  else out.push(`☀️ <b>${X[1]}</b>`);
  for (const { sp, sn, dep } of S) out.push(`⛰ <b>${esc(nm(sp))}</b> · ${sp.elev} ${X[3]}\n      ${sn.length ? `❄️ ${sn.map(d => `${dd(d.d)} ~${Math.round(d.sn)}`).join(' · ')}` : '❄️ —'}${dep ? `   ⛄ ${dep}` : ''}`);
  return out;
}
const MTT = { uz: ['🏔 <b>Tog‘lar: qor</b>', '❄️ yangi qor, sm · ⛄ qor qoplami, sm'], ru: ['🏔 <b>Горы: снег</b>', '❄️ свежий снег, см · ⛄ снежный покров, см'], en: ['🏔 <b>Mountains: snow</b>', '❄️ fresh snow, cm · ⛄ snow cover, cm'] };
const mtnCap = (M, L = 'uz') => { const l = mtnBi(M, L); return `${MTT[L][0]}\n\n${l[0]}\n\n${l.slice(1).join('\n')}\n\n<i>${MTT[L][1]}</i>`; };
async function keepMtn(env, M) { await langKeep(env, 'mtn', 'ru', mtnCap(M, 'ru'), [`${EVRAW}/mtn/mtn_ru.mp4?v=${Math.floor(Date.now() / 3600e3)}`]); await langKeep(env, 'mtn', 'en', mtnCap(M, 'en')); }
function spotLines(sp, M, lang) {
  const X = MTX[lang] || MTX.ru, today = todayTZ(), days = sp.days.filter(d => d.d >= today), snow = days.filter(d => d.sn >= (M.snow_cm || 2)), out = [];
  const qt = lines => `<blockquote>${lines.join('\n')}</blockquote>`;
  out.push(`⛰ <b>${esc(sp.name[lang] || sp.name.ru)}</b> · ${sp.elev} ${X.m} · <i>${esc(sp.area[lang] || sp.area.ru)}</i>`);
  if (snow.length) { out.push(`${X.snow}:`); out.push(qt(snow.slice(0, 4).map(d => `${dayLabel(d.d, lang)} — <b>~${Math.round(d.sn)} ${X.cm}</b>`))); } else out.push(X.noSnow);
  const rain = days.slice(0, 10).filter(d => (d.rn || 0) >= 2);
  if (rain.length) { out.push(`${X.rain}:`); out.push(qt(rain.slice(0, 4).map(d => `${dayLabel(d.d, lang)} — ~${Math.round(d.rn)} ${X.mm}`))); }
  if (days[0] && days[0].depth >= 1) out.push(`${X.cover}: <b>~${days[0].depth} ${X.cm}</b>`);
  const a = snow.length ? afterSnow(sp, snow[0].d) : null;
  if (a) out.push(`${X.after}:`, `<b>${dayW(a, lang)}</b>`);
  const g = days.slice(0, 10).filter(d => d.good > 0).sort((p, q) => q.good - p.good || (p.d < q.d ? -1 : 1)).slice(0, 3).sort((p, q) => p.d < q.d ? -1 : 1);
  if (g.length) { out.push(`${X.go}:`); out.push(qt(g.map(d => dayW(d, lang)))); } else out.push(X.noGo);
  return out;
}
// the segment buttons: one per place (two in a row, a snowflake where fresh snow is coming), all as text, the snow signal
async function mountainsKb(env, chat, lang, M, cur) {
  const X = MTX[lang] || MTX.ru, A = MTA[lang] || MTA.ru, today = todayTZ(), s = await mtnSub(env, chat);
  const b = M.spots.map(sp => ({ text: `${cur === sp.id ? '✅' : sp.days.some(d => d.d >= today && d.sn >= (M.snow_cm || 2)) ? '❄️' : '⛰'} ${sp.name[lang] || sp.name.ru}`, callback_data: `MP:${lang}:${sp.id}` }));
  const rows = []; for (let i = 0; i < b.length; i += 2) rows.push(b.slice(i, i + 2));
  rows.push([{ text: A.all, callback_data: `MA:${lang}` }]);
  rows.push([{ text: s ? X.unsub : X.sub, callback_data: `MS:${lang}`, style: s ? undefined : 'success' }]);
  rows.push([{ text: { uz: '🏔 Barcha tog‘lar · 7 kun (video)', ru: '🏔 Все горы Узбекистана · 7 дней (видео)', en: '🏔 All mountains of Uzbekistan · 7 days (video)' }[lang] || '🏔', callback_data: `UM:${lang}` }]);
  rows.push([notifBtn(lang, 'mtn')]);
  return { inline_keyboard: rows };
}
const CAMB = { ru: '📹 Амирсой — камеры сейчас', uz: '📹 Amirsoy — kameralar hozir', en: '📹 Amirsoy — webcams now' };
async function sendCam(env, chat, lang) {  // the last 30 seconds of the Amirsoy cameras that are online (tools/amirsoy_cam.py, every 12 minutes)
  // the newest recording: the branch's last commit straight from the API (the raw files' CDN can lag by minutes)
  const b = await ghApi(env, 'branches/cam').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const base = sha ? `https://raw.githubusercontent.com/${REPO}/${sha}` : `${EVRAW}/cam`;
  const M = await fetch(`${base}/meta.json${sha ? '' : `?v=${Math.floor(Date.now() / 120e3)}`}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!M || !M.ok) return tg(env, 'sendMessage', { chat_id: chat, text: { ru: '📹 Камеры Амирсоя сейчас не в сети — попробуйте позже.', uz: '📹 Amirsoy kameralari hozir ishlamayapti — keyinroq urinib ko‘ring.', en: '📹 The Amirsoy cameras are offline now — try later.' }[lang] });
  const w = M.weather, capFor = lg => { const L2 = lg === 'uz' ? 'uz' : 'ru'; return [`📹 <b>${{ ru: 'Амирсой', uz: 'Amirsoy', en: 'Amirsoy' }[lg]}</b> · ${M.cams.map(c => c[L2]).join(' · ')}`, `🕒 ${M.made.slice(8, 10)}.${M.made.slice(5, 7)} ${M.made.slice(11, 16)} ${{ ru: 'по Ташкенту', uz: 'Toshkent vaqti', en: 'Tashkent time' }[lg]}`,
    w ? `🌡 ${w.temperature_2m > 0 ? '+' : ''}${Math.round(w.temperature_2m)}° · 💨 ${Math.round(w.wind_speed_10m)} ${{ ru: 'м/с', uz: 'm/s', en: 'm/s' }[lg]}${w.snow_depth ? ` · ❄️ ${Math.round(w.snow_depth * 100)} ${{ ru: 'см снега', uz: 'sm qor', en: 'cm of snow' }[lg]}` : ''}` : '',
  ].filter(Boolean).join('\n'); };
  const camBi = () => [`📹 <b>Amirsoy · Амирсой</b> — ${M.cams.map(c => c.uz === c.ru ? c.uz : `${c.uz} · ${c.ru}`).join(', ')}`, `🕒 ${M.made.slice(8, 10)}.${M.made.slice(5, 7)} ${M.made.slice(11, 16)} · Toshkent vaqti · по Ташкенту`,
    w ? `🌡 ${w.temperature_2m > 0 ? '+' : ''}${Math.round(w.temperature_2m)}° · 💨 ${Math.round(w.wind_speed_10m)} m/s${w.snow_depth ? ` · ❄️ ${Math.round(w.snow_depth * 100)} sm qor · см снега` : ''}` : ''].filter(Boolean).join('\n');
  const cap = capFor(lang === 'en' || lang === 'ru' ? lang : 'uz'), vurl = sha ? `${base}/amirsoy.mp4` : `${base}/amirsoy.mp4?v=${M.made}`;
  if (chat === CHAN) { await langKeep(env, 'cam', 'ru', capFor('ru'), [vurl]); await langKeep(env, 'cam', 'en', capFor('en'), [vurl]); }
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  return tg(env, 'sendVideo', { chat_id: chat, video: sha ? `${base}/amirsoy.mp4` : `${base}/amirsoy.mp4?v=${M.made}`, caption: cap, parse_mode: 'HTML', supports_streaming: true, width: 1280, height: 720,
    ...(chat === CHAN ? { nosig: true, reply_markup: chanKb('cam') } : {}) });
}
async function chanFix(env) {
  const admin = await kv(env, 'admin'); if (!admin || (await kv(env, 'chan_fix_20261204'))) return;
  await setKv(env, 'chan_fix_20261204', '1');
  const m = await tg(env, 'sendMessage', { chat_id: CHAN, text: '.', disable_notification: true }); if (!m.ok) { await setKv(env, 'chan_fix_20261204', ''); return; }
  const N = m.result.message_id; await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: N });
  let del = 0;
  for (let id = N - 1; id > N - 15; id--) {
    const f = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true }); if (!f.ok) continue;
    await tg(env, 'deleteMessage', { chat_id: admin, message_id: f.result.message_id });
    if (/Узбекистан · вероятность осадков и температура|O‘zbekiston · yog‘ingarchilik ehtimoli va harorat/.test(f.result.caption || '') && (await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id })).ok) del++;
  }
  await setKv(env, `chan_rep_2026-12-04`, '');
  await tg(env, 'sendMessage', { chat_id: admin, text: `Канал: удалено постов с республиканским видео — ${del}. Новый пост уйдёт после пересборки видео.` });
}
// 04.12.2026 once: when the first forecast update after the district-fill change has finished, the region maps go to the owner in the bot
async function adminMapOnce(env) {
  const admin = await kv(env, 'admin'); if (!admin || (await kv(env, 'admin_map_20261204'))) return;
  const j = await ghApi(env, 'actions/workflows/update.yml/runs?status=success&per_page=3').then(r => r.ok ? r.json() : null).catch(() => null);
  const ok = j && (j.workflow_runs || []).some(r => Date.parse(r.created_at) > Date.parse('2026-12-04T12:47:00Z') && Date.now() - Date.parse(r.updated_at) > 4 * 60e3);
  if (!ok) return;
  await setKv(env, 'admin_map_20261204', '1');
  await sendRegions(env, admin, 'uz', 'UZ').catch(e => console.log('admin map', e && e.message));
}
async function camOnce(env) {  // 04.12.2026: the Amirsoy video had not updated since the day before; once a fresh recording of today is there, the channel gets it
  const k = 'cam_once_20261204'; if (await kv(env, k)) return;
  const b = await ghApi(env, 'branches/cam').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; if (!sha) return;
  const M = await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/meta.json`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!M || !M.ok || M.made.slice(0, 10) !== new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10)) return;
  await setKv(env, k, '1'); await sendCam(env, CHAN, 'uz');
}
async function sendMountains(env, chat, lang) {
  const X = MTX[lang] || MTX.ru, M = await mountainsData(env);
  if (!M || !M.spots) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  // the picture (10 days for every place) with the places as buttons under it
  if (chat === CHAN) return null;  // 21.12.2026 (the owner: «я просил же удалить это»): the old 10-day map film never goes to the channel; the 3D mountains film does (chanMtn3d, 09:30)
  if (chat < 0) {  // a group or channel: the picture and every place as text, no buttons
    await tg(env, 'sendPhoto', { chat_id: chat, photo: `${base(env)}/prob/mountains_${lang === 'uz' ? 'uz' : 'ru'}.png?v=${fresh()}`, caption: X.title, parse_mode: 'HTML' });
    return sendMountainText(env, chat, lang, null);
  }
  const kb = await mountainsKb(env, chat, lang, M), cap = `${X.title}\n${(MTA[lang] || MTA.ru).pick}`;
  if (kb && kb.inline_keyboard) kb.inline_keyboard.unshift([{ text: CAMB[lang] || CAMB.ru, callback_data: `CAM:${lang}:UZ` }]);  // the Amirsoy webcams, live
  // 21.12.2026 (the owner): the old 10-day map film is gone — the 3D mountains film (real relief, resorts and passes, 3 days) instead; the picture if it is not there
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const b3 = await ghApi(env, 'branches/mtn3d').then(r => r.ok ? r.json() : null).catch(() => null), s3 = b3 && b3.commit && b3.commit.sha, L3 = lang === 'uz' ? 'uz' : 'ru';
  if (s3) {
    const rv = await sendBranchVideo(env, chat, `https://raw.githubusercontent.com/${REPO}/${s3}/mtn3d_${L3}.mp4`, cap, kb, `mtn3d_${s3.slice(0, 7)}_${L3}.mp4`);
    if (rv && rv.ok) return rv;
  }
  const r = await tg(env, 'sendPhoto', { chat_id: chat, photo: `${base(env)}/prob/mountains_${lang === 'uz' ? 'uz' : 'ru'}.png?v=${fresh()}`, caption: cap, parse_mode: 'HTML', reply_markup: kb });
  return r.ok ? r : tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', reply_markup: kb });
}
// one place (id) or all of them as text, with the same buttons
async function sendMountainText(env, chat, lang, id) {
  const X = MTX[lang] || MTX.ru, M = await mountainsData(env);
  if (!M || !M.spots) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const spots = id ? M.spots.filter(sp => sp.id === id) : M.spots, out = id ? [] : [X.title];
  spots.forEach(sp => { if (out.length) out.push(''); out.push(...spotLines(sp, M, lang)); });
  out.push('', `<i>${X.foot}</i>`);
  return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n').slice(0, 4000), parse_mode: 'HTML', disable_web_page_preview: true, ...(chat > 0 ? { reply_markup: await mountainsKb(env, chat, lang, M, id) } : {}) });
}
// after each update: tell everyone who asked about NEW fresh snow in the next 6 days, with the best day to go (07–21 h)
async function mtnTick(env) {
  if (!env.DB) return; await db(env);
  const hour = new Date(Date.now() + TZ * 3600e3).getUTCHours();
  if (hour < 7 || hour > 21) return;
  const M = await mountainsData(env); if (!M || !M.spots) return;
  if ((await kv(env, 'mtn_made')) !== M.made) {
    const today = todayTZ(), lim = new Date(Date.now() + TZ * 3600e3 + 6 * 864e5).toISOString().slice(0, 10);
    const prev = JSON.parse((await kv(env, 'mtn_keys')) || '[]'), ev = [];
    for (const sp of M.spots) for (const d of sp.days) if (d.sn >= (M.snow_cm || 2) && d.d >= today && d.d <= lim && !prev.includes(`${sp.id}|${d.d}`)) ev.push({ id: sp.id, d: d.d });
    if (ev.length) {
      await setKv(env, 'mtn_new', JSON.stringify(ev)); await setKv(env, 'mtn_ver', M.made);
      await setKv(env, 'mtn_keys', JSON.stringify([...prev.slice(-200), ...ev.map(e => `${e.id}|${e.d}`)]));
    }
    await setKv(env, 'mtn_made', M.made);
  }
  const ver = await kv(env, 'mtn_ver'); if (!ver) return;
  const ev = JSON.parse((await kv(env, 'mtn_new')) || '[]'); if (!ev.length) return;
  const due = (await env.DB.prepare("SELECT * FROM mtn WHERE COALESCE(ver, '') <> ?1 LIMIT 10").bind(ver).all()).results;
  for (const s of due) {
    const lang = MTX[s.lang] ? s.lang : 'ru', X = MTX[lang], out = [X.alert]; if (!(await canNotify(env, s.chat_id))) { await env.DB.prepare('UPDATE mtn SET ver = ?2 WHERE chat_id = ?1').bind(s.chat_id, ver).run(); continue; }
    for (const e of ev) {
      const sp = M.spots.find(x => x.id === e.id), d = sp && sp.days.find(x => x.d === e.d); if (!d) continue;
      out.push('', `<b>${esc(sp.name[lang] || sp.name.ru)}</b> — ${dayLabel(d.d, lang)}: ${X.fresh(Math.round(d.sn), X.cm)} ${wIcon(d.code)}`);
      const a = afterSnow(sp, d.d); if (a) out.push(`${X.after}: <b>${dayW(a, lang)}</b>`);
    }
    const r = await tg(env, 'sendMessage', { chat_id: s.chat_id, text: out.join('\n'), parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: X.all, callback_data: `MT:${lang}` }]] } });
    if (!r.ok && /blocked|deactivated|chat not found|kicked/i.test(r.description || '')) { await env.DB.prepare('DELETE FROM mtn WHERE chat_id = ?1').bind(s.chat_id).run(); continue; }
    await env.DB.prepare('UPDATE mtn SET ver = ?2 WHERE chat_id = ?1').bind(s.chat_id, ver).run();
  }
}
// the menu is a keyboard under the input field (white buttons, as in the screenshot): one place for everything, no buttons under messages
const RKL = {
  ru: { fog: '🌫 Туман: где и когда', csearch: '🔎 Поиск страны или города', evv: '🎬 Видео: тучи 12 ч и 3 дня', brief: '☀️ Утренний брифинг', dyn: '📊 Динамика к прошлому году', rain: '🌧 Осадки и тучи', more: '⚙️ Ещё', traj: '🧭 Откуда придут осадки', hourly: '⏱ Сегодня и завтра по часам', regions: '🗺 Области', days: '🗓 Прогноз на 15 дней', video: '🎬 Видео-прогноз 15 дней', outlook: '📅 Недели и месяцы (карты)', mtn: '🏔 Горы: снег и поездки', now: '🌡 Погода на сегодня', air: '🌫 Воздух сегодня', cities: '🏙 Выбрать город', loc: '📍 Отправить моё место', countries: '🌍 Сменить страну', daily: '🔔 Прогноз каждое утро', notif: '⏰ Мои уведомления', accuracy: '🎯 Точность прогноза', alerts: '⚠️ Опасная погода', site: '🗺 Карта-сайт и глобус', home: '🏠 Главное меню', reset: '🔄 Начать заново', back: '⬅️ Назад', help: 'ℹ️ Инструкция' },
  uz: { fog: '🌫 Tuman: qayerda va qachon', csearch: '🔎 Davlat yoki shahar qidirish', evv: '🎬 Video: bulutlar 12 soat va 3 kun', brief: '☀️ Ertalabki brifing', dyn: '📊 O‘tgan yilga nisbatan dinamika', rain: '🌧 Yog‘in va bulutlar', more: '⚙️ Yana', traj: '🧭 Yog‘in qayerdan keladi', hourly: '⏱ Bugun va ertaga soatma-soat', regions: '🗺 Viloyatlar', days: '🗓 15 kunlik prognoz', video: '🎬 15 kunlik video-prognoz', outlook: '📅 Haftalar va oylar (xaritalar)', mtn: '🏔 Tog‘lar: qor va sayohat', now: '🌡 Bugungi ob-havo', air: '🌫 Bugungi havo sifati', cities: '🏙 Shaharni tanlash', loc: '📍 Joyimni yuborish', countries: '🌍 Davlatni almashtirish', daily: '🔔 Har tongi prognoz', notif: '⏰ Bildirishnomalarim', accuracy: '🎯 Prognoz aniqligi', alerts: '⚠️ Xavfli ob-havo', site: '🗺 Xarita-sayt va globus', home: '🏠 Bosh menyu', reset: '🔄 Qaytadan boshlash', back: '⬅️ Orqaga', help: 'ℹ️ Yo‘riqnoma' },
  en: { fog: '🌫 Fog: where and when', csearch: '🔎 Find a country or city', evv: '🎬 Video: clouds 12 hours and 3 days', brief: '☀️ Morning summary', dyn: '📊 Compared with last year', rain: '🌧 Precipitation and clouds', more: '⚙️ More', traj: '🧭 Where the rain comes from', hourly: '⏱ Today and tomorrow by the hour', regions: '🗺 Regions', days: '🗓 15-day forecast', video: '🎬 15-day video forecast', outlook: '📅 Weeks and months (maps)', mtn: '🏔 Mountains: snow and trips', now: '🌡 Today’s weather', air: '🌫 Air quality today', cities: '🏙 Choose a city', loc: '📍 Send my location', countries: '🌍 Change country', daily: '🔔 Forecast every morning', notif: '⏰ My notifications', accuracy: '🎯 Forecast accuracy', alerts: '⚠️ Dangerous weather', site: '🗺 Map website and globe', home: '🏠 Main menu', reset: '🔄 Start over', back: '⬅️ Back', help: 'ℹ️ Guide' } };
// the labels the keyboard had before (people may still have the old keyboard on their phone): they keep working
const RKL_OLD = {
  ru: { regions: '🗺 Погода по регионам', days: '🗓 15 дней', video: '🎬 Видео на 15 дней', outlook: '📅 Недели и месяцы', mtn: '🏔 Горы и снег', now: '🌡 Сейчас', cities: '🏙 Города', loc: '📍 Мой город', countries: '🌍 Страны', daily: '🔔 Каждый день', accuracy: '🎯 Точность', alerts: '⚠️ Предупреждения', site: '🗺 Сайт и глобус', home: '🏠 Главная', reset: '🔄 Сбросить', help: 'ℹ️ Помощь' },
  uz: { regions: '🗺 Viloyatlar bo‘yicha', days: '🗓 15 kun', video: '🎬 15 kunlik video', outlook: '📅 Haftalar va oylar', mtn: '🏔 Tog‘lar va qor', now: '🌡 Hozir', cities: '🏙 Shaharlar', loc: '📍 Mening shahrim', countries: '🌍 Davlatlar', daily: '🔔 Har kuni', accuracy: '🎯 Aniqlik', alerts: '⚠️ Ogohlantirishlar', site: '🗺 Sayt va globus', reset: '🔄 Qayta boshlash', help: 'ℹ️ Yordam' },
  en: { regions: '🗺 By regions', days: '🗓 15 days', video: '🎬 15-day video', outlook: '📅 Weeks and months', mtn: '🏔 Mountains and snow', now: '🌡 Now', cities: '🏙 Cities', loc: '📍 My location', countries: '🌍 Countries', daily: '🔔 Every day', accuracy: '🎯 Accuracy', alerts: '⚠️ Alerts', site: '🗺 Website and globe', reset: '🔄 Reset', help: 'ℹ️ Help' } };
// the satellite videos (tools/sat_videos.py, the workflow sat.yml every ~30 min, kept on the repository's "sat" branch)
const SATX = { ru: { cl: '🛰 Спутник онлайн: тучи и осадки', rn: '🌧 Видео со спутника: где идут осадки', capc: 'Спутник Meteosat (EUMETSAT) за 6 часов: белое — ясно, серое — тучи, синее — осадки', capr: 'Где идут осадки: оценка со спутника (H SAF) за 6 часов',
    last: 'последний снимок', none: 'Видео со спутника готовится — загляните через несколько минут.' },
  uz: { cl: '🛰 Sun’iy yo‘ldosh onlayn: bulut va yog‘in', rn: '🌧 Sun’iy yo‘ldosh videosi: yog‘in qayerda', capc: 'Meteosat (EUMETSAT), 6 soat: oq — ochiq osmon, kulrang — bulut, ko‘k — yog‘in', capr: 'Yog‘in qayerda: sun’iy yo‘ldosh bahosi (H SAF), 6 soat',
    last: 'oxirgi surat', none: 'Sun’iy yo‘ldosh videosi tayyorlanmoqda — bir necha daqiqadan keyin qarang.' },
  en: { cl: '🛰 Satellite live: clouds and precipitation', rn: '🌧 Satellite video: where it is raining', capc: 'Meteosat (EUMETSAT), 6 hours: white — clear, grey — cloud, blue — precipitation', capr: 'Where it is raining: satellite estimate (H SAF), 6 hours',
    last: 'latest image', none: 'The satellite video is being made — look again in a few minutes.' } };
const satRaw = (f, ref = 'sat') => `https://raw.githubusercontent.com/${REPO}/${ref}/${f}`;
// the newest commit of the "sat" branch: its files by commit are never served stale by GitHub's cache (the branch name is, up to 5 min)
async function satRef(env) { const r = await ghApi(env, 'commits/sat').then(x => x.ok ? x.json() : null).catch(() => null); return r && r.sha ? r.sha : 'sat'; }
async function sendSat(env, chat, lang, rid, kind) {
  const X = SATX[lang] || SATX.ru, L = lang === 'uz' ? 'uz' : 'ru';
  const ref = await satRef(env), meta = await fetch(satRaw('meta.json', ref)).then(r => r.ok ? r.json() : null).catch(() => null);
  const v = meta && await fetch(satRaw(`${rid}_${kind}_${L}.mp4`, ref)).then(r => r.ok ? r.arrayBuffer() : null).catch(() => null);
  if (!v) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const t = new Date(Date.parse(kind === 'rain' ? meta.rain : meta.last) + (rid === 'KG' ? 6 : 5) * 3600e3).toISOString().slice(11, 16);
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('supports_streaming', 'true');
  if (chat === CHAN) {  // the channel: one caption uz then ru, English behind the button
    const c = L2 => (SATX[L2] || SATX.ru)[kind === 'rain' ? 'capr' : 'capc'];
    fd.append('caption', promo(`🛰 <b>Sun’iy yo‘ldosh · 6 soat</b>\n${c('uz')}\n🕓 ${SATX.uz.last}: ${t}`)); fd.append('parse_mode', 'HTML'); fd.append('reply_markup', JSON.stringify(chanKb('sat6')));
    await langKeep(env, 'sat6', 'ru', `🛰 <b>Спутник · 6 часов</b>\n${c('ru')}\n🕓 ${SATX.ru.last}: ${t}`, [satRaw(`${rid}_${kind}_ru.mp4`, ref)]); await langKeep(env, 'sat6', 'en', `🛰 <b>Satellite · 6 hours</b>\n${c('en')}\n🕓 ${SATX.en.last}: ${t}`);
  } else fd.append('caption', sig(`${FLAG[rid]} ${NAMES[rid][lang]} · ${kind === 'rain' ? X.capr : X.capc} · ${X.last} ${t}`));
  fd.append('video', new Blob([v], { type: 'video/mp4' }), `${rid}_${kind}.mp4`);
  return fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd }).then(r => r.json()).catch(() => null);
}
// keep the satellite videos fresh: GitHub's schedule is unreliable, so the bot asks for a new one when the last is over 35 min old
async function satTick(env) {  // every 10 minutes: a new snapshot at EUMETSAT → new videos at once (they take ~3 min)
  if (!env.GH_TOKEN) return;
  const meta = await fetch(satRaw('meta.json', await satRef(env))).then(r => r.ok ? r.json() : null).catch(() => null);
  const cap = await fetch('https://view.eumetsat.int/geoserver/msg_iodc/ir108/wms?service=WMS&request=GetCapabilities&version=1.3.0').then(r => r.ok ? r.text() : '').catch(() => '');
  const m = cap.match(/<Dimension[^>]*name="time"[^>]*default="([^"]+)"/), newest = m ? Date.parse(m[1]) : 0;
  const have = meta ? Date.parse(meta.last) : 0;
  if (newest && newest <= have) return;  // nothing newer yet
  if (meta && Date.now() - Date.parse(meta.made) < 40 * 60e3) return;  // a new video every 40 minutes
  if (Date.now() - +(await kv(env, 'sat_kick') || 0) < 7 * 60e3) return;  // asked a moment ago: it is being made
  await setKv(env, 'sat_kick', String(Date.now()));
  await ghApi(env, 'actions/workflows/sat.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main' }), headers: { 'content-type': 'application/json' } });
}
// ---- ☀️ the morning briefing: one card — today at the person's place, against the same weekday last year, rain hours, gusts, warnings, tomorrow
const BRX = {
  ru: { hi: '☀️ <b>Доброе утро! Брифинг на {d}</b>', day: 'Днём', night: 'ночью', ly: '📊 К прошлому году ({d}): <b>{x}°</b> — {w}', warmer: 'теплее', colder: 'холоднее', same: 'так же',
    rain: '🌧 Осадки: {p}%, ~{mm} мм{h}', hrs: ', {a}:00–{b}:00', dry: '🌤 Без осадков', gust: '💨 Порывы до {g} м/с', tom: '➡️ Завтра: {i} {a}…{b}°, осадки {p}% · к прошлому году {x}°',
    big: '‼️ Завтра заметно {w}, чем год назад', hourly: '⏱ По часам', sat: '🛰 Спутник сейчас', dyn: '📊 Динамика', src: 'ECMWF · ERA5', mon: ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'], wd: ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'] },
  uz: { hi: '☀️ <b>Xayrli tong! {d} uchun brifing</b>', day: 'Kunduzi', night: 'kechasi', ly: '📊 O‘tgan yilga nisbatan ({d}): <b>{x}°</b> — {w}', warmer: 'iliqroq', colder: 'sovuqroq', same: 'xuddi shunday',
    rain: '🌧 Yog‘in: {p}%, ~{mm} mm{h}', hrs: ', {a}:00–{b}:00', dry: '🌤 Yog‘insiz', gust: '💨 Shamol shiddati {g} m/s gacha', tom: '➡️ Ertaga: {i} {a}…{b}°, yog‘in {p}% · o‘tgan yilga {x}°',
    big: '‼️ Ertaga o‘tgan yildan sezilarli {w}', hourly: '⏱ Soatma-soat', sat: '🛰 Sun’iy yo‘ldosh', dyn: '📊 Dinamika', src: 'ECMWF · ERA5', mon: ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'], wd: ['ya', 'du', 'se', 'ch', 'pa', 'ju', 'sh'] } };
BRX.en = { hi: '☀️ <b>Good morning! Briefing for {d}</b>', day: 'Day', night: 'night', ly: '📊 Against last year ({d}): <b>{x}°</b> — {w}', warmer: 'warmer', colder: 'colder', same: 'the same',
  rain: '🌧 Precipitation: {p}%, ~{mm} mm{h}', hrs: ', {a}:00–{b}:00', dry: '🌤 No precipitation', gust: '💨 Gusts up to {g} m/s', tom: '➡️ Tomorrow: {i} {a}…{b}°, precipitation {p}% · vs last year {x}°',
  big: '‼️ Tomorrow is noticeably {w} than a year ago', hourly: '⏱ By the hour', sat: '🛰 Satellite now', dyn: '📊 Dynamics', src: 'ECMWF · ERA5', mon: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], wd: ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'] };
const BRC = { UZ: [41.31, 69.28], KZ: [51.17, 71.45], KG: [42.87, 74.59], TJ: [38.56, 68.79], TM: [37.95, 58.38] };
async function chanBriefTexts(env) {  // 07:10 Tashkent today and tomorrow, in uz / ru / en
  const [lat, lon] = BRC.UZ, q = `latitude=${lat}&longitude=${lon}&timezone=auto`;
  const f = await fetch(`https://api.open-meteo.com/v1/forecast?${q}&daily=weather_code,temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max&hourly=precipitation&wind_speed_unit=ms&forecast_days=2&models=ecmwf_ifs025`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!f || !f.daily) return null;
  const D = f.daily, d0 = new Date(D.time[0] + 'T00:00:00Z'), ly = i => new Date(d0.getTime() + (i - 364) * 864e5).toISOString().slice(0, 10);
  const a = await fetch(`https://archive-api.open-meteo.com/v1/archive?${q}&daily=temperature_2m_mean&start_date=${ly(0)}&end_date=${ly(1)}`).then(r => r.ok ? r.json() : null).catch(() => null);
  const dm = i => a && a.daily && a.daily.temperature_2m_mean[i] != null && D.temperature_2m_mean[i] != null ? D.temperature_2m_mean[i] - a.daily.temperature_2m_mean[i] : null;
  const t = x => `${x > 0.5 ? '+' : x < -0.5 ? '−' : ''}${Math.abs(Math.round(x))}°`, pad = h => String(h).padStart(2, '0'), H = f.hourly ? f.hourly.precipitation : [];
  const AL = await alertsData(env).catch(() => null), al = AL ? AL.items.filter(x => x.region === 'UZ' && (x.date === D.time[0] || x.date === D.time[1])).slice(0, 2) : [];
  const dL = (d, M) => { const x = new Date(d + 'T12:00:00Z'); return M === 'uz' ? `${x.getUTCDate()}-${UZMN[x.getUTCMonth()]}` : M === 'ru' ? `${x.getUTCDate()} ${RUMN[x.getUTCMonth()]}` : dEN(d); };
  const one = M => {
    const lab = (u, r, e) => M === 'ru' ? r : M === 'en' ? e : u;
    const day = i => { const c = D.weather_code[i], out = [`${wmoIcon(c, true)} <b>${(WMO[M] || WMO.ru)[c] || ''}</b>`];
      out.push(`🌡 ${lab('kunduzi', 'днём', 'day')} <b>${t(D.temperature_2m_max[i])}</b> · ${lab('tunda', 'ночью', 'night')} <b>${t(D.temperature_2m_min[i])}</b>`);
      const x = dm(i); if (x != null) out.push(`📊 ${lab('o‘tgan yilga nisbatan', 'к прошлому году', 'vs last year')}: <b>${x > 0 ? '+' : x < 0 ? '−' : '±'}${Math.abs(x).toFixed(1).replace('.', M === 'en' ? '.' : ',')}°</b> — ${x > 0.5 ? lab('iliqroq', 'теплее', 'warmer') : x < -0.5 ? lab('sovuqroq', 'холоднее', 'colder') : lab('xuddi shunday', 'так же', 'the same')}`);
      const wet = H.slice(i * 24, i * 24 + 24).map((v, j) => v >= 0.1 ? j : -1).filter(j => j >= 0), mm = D.precipitation_sum[i] || 0, pp = D.precipitation_probability_max[i] ?? 0;
      out.push(mm >= 0.3 || pp >= 50 ? `🌧 ${lab('yog‘in', 'осадки', 'precipitation')} ${pp}%, ~${mm < 1 ? mm.toFixed(1) : Math.round(mm)} ${lab('mm', 'мм', 'mm')}${wet.length ? `, ${pad(wet[0])}:00–${pad(wet[wet.length - 1] + 1)}:00` : ''}` : `🌤 ${lab('yog‘insiz', 'без осадков', 'no precipitation')}`);
      if ((D.wind_gusts_10m_max[i] || 0) >= 10) out.push(`💨 ${lab('shamol shiddati', 'порывы ветра до', 'gusts up to')} ${Math.round(D.wind_gusts_10m_max[i])} ${lab('m/s gacha', 'м/с', 'm/s')}`);
      return `<blockquote>${out.join('\n')}</blockquote>`; };
    const alx = al.length ? alertText(al, M).split('\n').filter(l => /^[^\s<]/.test(l) && !/<b>[^<]*<\/b>$/.test(l)).slice(-2).map(l => l.replace(/^\S+\s/, '')) : [];
    return [`☀️ <b>${lab('Xayrli tong!', 'Доброе утро!', 'Good morning!')}</b>\n📍 <b>${lab('Toshkent', 'Ташкент', 'Tashkent')}</b>`,
      `📅 <b>${lab('Bugun', 'Сегодня', 'Today')}</b>, ${dL(D.time[0], M)}\n${day(0)}`, alx.length ? `⚠️ <b>${lab('Ogohlantirish', 'Предупреждение', 'Warning')}</b>\n<blockquote>${alx.join('\n')}</blockquote>` : '',
      D.time[1] ? `➡️ <b>${lab('Ertaga', 'Завтра', 'Tomorrow')}</b>, ${dL(D.time[1], M)}\n${day(1)}` : '', `<i>ECMWF · ERA5</i>\n<i>${DISC[M]}</i>`].filter(Boolean).join('\n\n');
  };
  return { uz: one('uz'), ru: one('ru'), en: one('en') };
}
async function chanBrief(env, to = CHAN, edit = 0) {  // the channel: the Uzbek text; Russian and English behind the buttons
  const T = await chanBriefTexts(env); if (!T) return { ok: false, description: 'no forecast' };
  if (to === CHAN) { await langKeep(env, 'brief', 'ru', T.ru); await langKeep(env, 'brief', 'en', T.en); }
  return tg(env, edit ? 'editMessageText' : 'sendMessage', { chat_id: to, ...(edit ? { message_id: edit } : {}), text: T.uz, parse_mode: 'HTML', nosig: true, disable_web_page_preview: true, reply_markup: BRIEF_KB });
}
async function sendBrief(env, chat, lang, rid) {
  if (chat === CHAN) return chanBrief(env);
  const X = BRX[lang] || BRX.ru, u = chat > 0 ? await getUser(env, chat) : null, pl = u && u.place ? JSON.parse(u.place) : null;
  const [lat, lon] = pl ? [+pl[0], +pl[1]] : (BRC[rid] || BRC.UZ), np = await nearestPlace(env, lat, lon, 40);
  const q = `latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&timezone=auto`;
  const f = await fetch(`https://api.open-meteo.com/v1/forecast?${q}&daily=weather_code,temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max&hourly=precipitation&wind_speed_unit=ms&forecast_days=2&models=ecmwf_ifs025`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!f || !f.daily) return tg(env, 'sendMessage', { chat_id: chat, text: (T[lang] || T.ru).none });
  const D = f.daily, d0 = new Date(D.time[0] + 'T00:00:00Z'), ly = i => new Date(d0.getTime() + (i - 364) * 864e5).toISOString().slice(0, 10);
  const a = await fetch(`https://archive-api.open-meteo.com/v1/archive?${q}&daily=temperature_2m_mean,temperature_2m_max&start_date=${ly(0)}&end_date=${ly(1)}`).then(r => r.ok ? r.json() : null).catch(() => null);
  const BM = { ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] }[lang] || [];
  const dl = dt => `${(WDF[lang] || WDF.ru)[dt.getUTCDay()]}, ${dt.getUTCDate()} ${BM[dt.getUTCMonth()]}`, sg = x => (x > 0 ? '+' : x < 0 ? '−' : '±') + Math.abs(x).toFixed(1).replace('.', lang === 'ru' ? ',' : '.');
  const t = x => `${x > 0 ? '+' : ''}${Math.round(x)}`;
  const TT = { ru: { today: 'Сегодня', tom: 'Завтра', al: 'Предупреждения', feel: 'Погода' }, uz: { today: 'Bugun', tom: 'Ertaga', al: 'Ogohlantirishlar', feel: 'Ob-havo' }, en: { today: 'Today', tom: 'Tomorrow', al: 'Warnings', feel: 'Weather' } }[lang] || {};
  const out = [X.hi.replace('{d}', dl(d0)), `📍 <b>${np ? esc(pname(np, lang)) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`}</b>`, '', `━━━━━━━━━━━━━━━`, `📅 <b>${TT.today}</b>`], tb = [];
  tb.push(`${wmoIcon(D.weather_code[0], true)} <b>${((WMO[lang] || WMO.ru)[D.weather_code[0]] || '')}</b>`, `🌡 ${X.day} <b>${t(D.temperature_2m_max[0])}°</b> · ${X.night} <b>${t(D.temperature_2m_min[0])}°</b>`);
  const dm = i => a && a.daily && a.daily.temperature_2m_mean[i] != null && D.temperature_2m_mean[i] != null ? D.temperature_2m_mean[i] - a.daily.temperature_2m_mean[i] : null;
  const w = x => x > 0.5 ? X.warmer : x < -0.5 ? X.colder : X.same;
  if (dm(0) != null) tb.push(X.ly.replace('{d}', dl(new Date(d0.getTime() - 364 * 864e5)) + ' ' + (d0.getUTCFullYear() - 1)).replace('{x}', sg(dm(0))).replace('{w}', w(dm(0))));
  const H = f.hourly ? f.hourly.precipitation.slice(0, 24) : [], wet = H.map((x, i) => x >= 0.1 ? i : -1).filter(i => i >= 0);
  const mm = D.precipitation_sum[0] || 0, pp = D.precipitation_probability_max[0] ?? 0;
  tb.push(mm >= 0.3 || pp >= 50 ? X.rain.replace('{p}', pp).replace('{mm}', mm < 1 ? mm.toFixed(1) : Math.round(mm)).replace('{h}', wet.length ? X.hrs.replace('{a}', String(wet[0]).padStart(2, '0')).replace('{b}', String(wet[wet.length - 1] + 1).padStart(2, '0')) : '') : X.dry);
  if ((D.wind_gusts_10m_max[0] || 0) >= 10) tb.push(X.gust.replace('{g}', Math.round(D.wind_gusts_10m_max[0])));
  out.push(`<blockquote>${tb.join('\n')}</blockquote>`);
  const A = await alertsData(env).catch(() => null), today = D.time[0], tom = D.time[1];
  const al = A ? A.items.filter(i => i.region === rid && (i.date === today || i.date === tom)).slice(0, 3) : [];
  if (al.length) { const txt = alertText(al, lang).split('\n').filter(l => /^[^\s<]/.test(l) && !/<b>[^<]*<\/b>$/.test(l)).slice(-3); out.push('', `⚠️ <b>${TT.al}</b>`, `<blockquote>${txt.map(l => l.replace(/^\S+\s/, '')).join('\n')}</blockquote>`); }
  if (D.time.length > 1) {
    const tl = [`${wmoIcon(D.weather_code[1], true)} <b>${((WMO[lang] || WMO.ru)[D.weather_code[1]] || '')}</b>`, `🌡 ${X.day} <b>${t(D.temperature_2m_max[1])}°</b> · ${X.night} <b>${t(D.temperature_2m_min[1])}°</b>`, `💧 ${D.precipitation_probability_max[1] ?? 0}%`];
    if (dm(1) != null) tl.push(X.ly.replace('{d}', dl(new Date(d0.getTime() + 864e5 - 364 * 864e5)) + ' ' + (d0.getUTCFullYear() - 1)).replace('{x}', sg(dm(1))).replace('{w}', w(dm(1))));
    if (dm(1) != null && Math.abs(dm(1)) >= 5) tl.push(X.big.replace('{w}', w(dm(1))));
    out.push('', `━━━━━━━━━━━━━━━`, `➡️ <b>${TT.tom}</b> · ${dl(new Date(d0.getTime() + 864e5))}`, `<blockquote>${tl.join('\n')}</blockquote>`);
  }
  out.push('', `<i>${X.src}</i>`);
  const kb = [[{ text: X.hourly, callback_data: `MA:${lang}:hourly` }, ], ...(rid === 'UZ' ? [[{ text: X.dyn, callback_data: `MA:${lang}:dyn` }]] : [])];
  return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n'), parse_mode: 'HTML', reply_markup: { inline_keyboard: kb } });
}

// ---- weather against last year: a short summary, the interactive page and two videos (made 3 times a day on the "lfl" branch)
const lflRaw = (f, ref) => `https://raw.githubusercontent.com/otabekvafoev92-del/ob-havo-ecmwf/${ref || 'lfl'}/${f}`;
async function lflRef(env) { const r = await ghApi(env, 'commits/lfl').then(x => x.ok ? x.json() : null).catch(() => null); return r && r.sha ? r.sha : 'lfl'; }
const DYN = {
  ru: { h: '📊 <b>Погода против прошлого года</b> · Узбекистан (среднее по 14 центрам регионов), LFL — те же дни недели год назад', m: 'Этот месяц', w: 'С начала года',
    pdf: '📄 PDF-отчёт с графиками и выводами', pdfc: '📄 Погода против прошлого года · PDF: главное, недели, месяц, регионы, показатели для бизнеса', xl: '📥 Excel-отчёт: регионы и 199 районов', xlc: '📊 Погода против прошлого года · Excel: сводка, недели, районы (8 недель + прогноз), этот месяц по дням', open: '📈 Интерактивно: регион, район, координаты', vw: '🎬 Видео: по неделям с начала года', vm: '🎬 Видео: этот месяц по дням', none: 'Данные готовятся, попробуйте через несколько минут.',
    note: 'Данные: ERA5 и прогноз ECMWF (модель, не метеостанции).' },
  uz: { h: '📊 <b>Ob-havo o‘tgan yilga nisbatan</b> · O‘zbekiston (14 viloyat markazi o‘rtachasi), LFL — o‘tgan yilning shu hafta kunlari', m: 'Shu oy', w: 'Yil boshidan',
    pdf: '📄 PDF-hisobot: grafiklar va xulosalar', pdfc: '📄 Ob-havo o‘tgan yilga nisbatan · PDF: asosiy, haftalar, oy, viloyatlar, biznes ko‘rsatkichlari', xl: '📥 Excel-hisobot: viloyatlar va 199 tuman', xlc: '📊 Ob-havo o‘tgan yilga nisbatan · Excel: xulosa, haftalar, tumanlar (8 hafta + prognoz), shu oy kunlar bo‘yicha', open: '📈 Interaktiv: viloyat, tuman, koordinata', vw: '🎬 Video: yil boshidan haftalar', vm: '🎬 Video: shu oy kunlar bo‘yicha', none: 'Ma’lumot tayyorlanmoqda, birozdan keyin urinib ko‘ring.',
    note: 'Ma’lumot: ERA5 va ECMWF prognozi (model, meteostansiya emas).' },
  en: { h: '📊 <b>Weather against last year</b> · Uzbekistan (average of the 14 regional centres), LFL — the same weekdays a year ago', m: 'This month', w: 'Year to date',
    pdf: '📄 PDF report with charts and conclusions', pdfc: '📄 Weather against last year · PDF: the main points, weeks, month, regions, business indicators', xl: '📥 Excel report: regions and 199 districts', xlc: '📊 Weather against last year · Excel: summary, weeks, districts (8 weeks + forecast), this month by day', open: '📈 Interactive: region, district, coordinates', vw: '🎬 Video: by week since the start of the year', vm: '🎬 Video: this month by day', none: 'The data is being prepared, try again in a few minutes.',
    note: 'Data: ERA5 and the ECMWF forecast (a model, not weather stations).' } };
async function sendDyn(env, chat, lang) {
  const L = lang === 'uz' ? 'uz' : 'ru', X = DYN[lang] || DYN[L], ref = await lflRef(env);
  const [w, m] = await Promise.all(['weeks', 'month'].map(k => fetch(lflRaw(`UZ_${k}_${L}.json`, ref)).then(r => r.ok ? r.json() : null).catch(() => null)));
  const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const block = (t, o, n) => o ? `\n\n<b>${t}</b>\n` + o.lines.slice(0, n).map(x => '• ' + esc(x)).join('\n') : '';
  const text = w || m ? X.h + block(X.m, m, 4) + block(X.w, w, 5) + `\n\n<i>${X.note}</i>` : `${X.h}\n\n${X.none}`;
  return tg(env, 'sendMessage', { chat_id: chat, text, parse_mode: 'HTML', reply_markup: { inline_keyboard: [
    [{ text: X.open, web_app: { url: site(env, `lfl.html?lang=${L}`) } }], [{ text: X.vm, callback_data: `DV:${L}:month` }], [{ text: X.vw, callback_data: `DV:${L}:weeks` }], [{ text: X.pdf, callback_data: `DV:${L}:pdf` }], [{ text: X.xl, callback_data: `DV:${L}:xlsx` }]] } });
}
async function sendDynXlsx(env, chat, lang, ext = 'xlsx') {  // the Excel or PDF report (made with the videos, 3 times a day)
  const L = lang === 'uz' ? 'uz' : 'ru', X = DYN[lang] || DYN[L], ref = await lflRef(env);
  const f = await fetch(lflRaw(`UZ_lfl_${L}.${ext}`, ref)).then(r => r.ok ? r.arrayBuffer() : null).catch(() => null);
  if (!f) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_document' });
  const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', sig(ext === 'pdf' ? X.pdfc : X.xlc));
  fd.append('document', new Blob([f], { type: ext === 'pdf' ? 'application/pdf' : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), `${L === 'uz' ? 'ob-havo_otgan_yil' : 'pogoda_vs_proshlyi_god'}_${todayTZ()}.${ext}`);
  return fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd }).then(r => r.json()).catch(() => null);
}
async function sendDynVideo(env, chat, lang, kind) {
  const L = lang === 'uz' ? 'uz' : 'ru', X = DYN[lang] || DYN[L], ref = await lflRef(env);
  const [v, j] = await Promise.all([fetch(lflRaw(`UZ_${kind}_${L}.mp4`, ref)).then(r => r.ok ? r.arrayBuffer() : null).catch(() => null), fetch(lflRaw(`UZ_${kind}_${L}.json`, ref)).then(r => r.ok ? r.json() : null).catch(() => null)]);
  if (!v) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('supports_streaming', 'true');
  fd.append('caption', sig(`📊 ${j ? j.title : ''} · ${j ? j.name : ''}`.slice(0, 1000)));
  fd.append('reply_markup', JSON.stringify({ inline_keyboard: [[{ text: X.open, web_app: { url: site(env, `lfl.html?lang=${L}`) } }], [{ text: kind === 'month' ? X.vw : X.vm, callback_data: `DV:${L}:${kind === 'month' ? 'weeks' : 'month'}` }]] }));
  fd.append('video', new Blob([v], { type: 'video/mp4' }), `UZ_${kind}.mp4`);
  return fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd }).then(r => r.json()).catch(() => null);
}
const MOREM = { ru: '⚙️ <b>Ещё</b>', uz: '⚙️ <b>Yana</b>', en: '⚙️ <b>More</b>' };
function moreMenu(env, chat, lang, rid) {
  const R = RKL[lang] || RKL.ru, a = k => ({ text: R[k], callback_data: `MA:${lang}:${k}` });
  return tg(env, 'sendMessage', { chat_id: chat, text: MOREM[lang] || MOREM.ru, parse_mode: 'HTML', reply_markup: { inline_keyboard: [
    [a('air'), a('alerts')], ...(rid === 'UZ' ? [[a('mtn'), a('dyn')]] : []), [a('notif'), a('daily')], [a('brief'), a('cities')], [a('accuracy')], [{ text: lang === 'uz' ? '📊 Ob-havo o‘tgan yilga nisbatan' : '📊 Погода против прошлого года', web_app: { url: site(env, `lfl.html?lang=${lang}`) } }], [{ text: R.site, web_app: { url: site(env, `prob/${rid}/${lang}/prob`) } }],
    ...(TRJ.has(rid) ? [] : []), [a('help'), a('reset')]] } });
}
const rkAct = text => { if (['🌡 Погода сейчас', '🌡 Hozirgi ob-havo', '🌡 Weather now'].includes(text)) return 'now'; for (const L of [...Object.values(RKM), ...Object.values(RKS), ...Object.values(RKS_OLD), ...Object.values(RKS_PREV), ...Object.values(RKL), ...Object.values(RKL_OLD)]) for (const [k, v] of Object.entries(L)) if (v === text) return k; return null; };
// the main keyboard: 2 × 3 by geography — Uzbekistan and the world first, then my place and the mountains, then the videos and the settings
const RKM = {  // the main menu (06.12.2026): «Now» alone, then pairs. The keys are the actions that already exist (now, hourly, days, alerts, settings, loc) + today, tomorrow, maps
  ru: { now: '🌤 Сейчас', today: '📅 Сегодня', tomorrow: '🌙 Завтра', hourly: '🕐 По часам', days: '📆 15 дней', maps: '🗺 Карты', radar: '📡 Радар', alerts: '⚠️ Опасности', loc: '📍 Мой город', settings: '⚙️ Настройки' },
  uz: { now: '🌤 Hozir', today: '📅 Bugun', tomorrow: '🌙 Ertaga', hourly: '🕐 Soatma-soat', days: '📆 15 kun', maps: '🗺 Xaritalar', radar: '📡 Radar', alerts: '⚠️ Xavflar', loc: '📍 Mening shahrim', settings: '⚙️ Sozlamalar' },
  en: { now: '🌤 Now', today: '📅 Today', tomorrow: '🌙 Tomorrow', hourly: '🕐 Hourly', days: '📆 15 days', maps: '🗺 Maps', radar: '📡 Radar', alerts: '⚠️ Hazards', loc: '📍 My city', settings: '⚙️ Settings' } };
const RKS = {
  ru: { uzb: '🇺🇿 Узбекистан', world: '🌍 Мир', loc: '📍 Мой город', mtnair: '⛰️ Погода в горах', video: '▶️ Прогноз', settings: '⚙️ Настройки' },
  uz: { uzb: '🇺🇿 O‘zbekiston', world: '🌍 Dunyo', loc: '📍 Mening shahrim', mtnair: '⛰️ Tog‘larda ob-havo', video: '▶️ Prognoz', settings: '⚙️ Sozlamalar' },
  en: { uzb: '🇺🇿 Uzbekistan', world: '🌍 World', loc: '📍 My city', mtnair: '⛰️ Mountain weather', video: '▶️ Forecast', settings: '⚙️ Settings' } };
const RKS_PREV = { ru: { video: '▶️ Видео' }, uz: { video: '▶️ Videolar' }, en: { video: '▶️ Videos' } };  // the label before 05.12.2026 (people keep the old keyboard until it is replaced)
const RKS_OLD = {  // the earlier keyboard (people still have it until it is replaced)
  ru: { fc: '🌤 Прогноз', video: '🎬 Видео', regions: '🗺 Регионы', countries: '🌍 Страны', mtnair: '🏔 Горы · воздух', air: '🌫 Воздух', loc: '📍 Мой город', settings: '⚙️ Настройки' },
  uz: { fc: '🌤 Prognoz', video: '🎬 Video', regions: '🗺 Viloyatlar', countries: '🌍 Davlatlar', mtnair: '🏔 Tog‘lar · havo', air: '🌫 Havo sifati', loc: '📍 Mening shahrim', settings: '⚙️ Sozlamalar' },
  en: { fc: '🌤 Forecast', video: '🎬 Video', regions: '🗺 Regions', countries: '🌍 Countries', mtnair: '🏔 Mountains · air', air: '🌫 Air quality', loc: '📍 My city', settings: '⚙️ Settings' } };
function replyKb(env, lang, id) {  // 06.12.2026: the main menu is no longer a keyboard under the input field: wide buttons under the message (callback MM:lang:key → the same action as the old text button)
  const M = RKM[lang] || RKM.ru, X = RKS[lang] || RKS.ru, k = (t, key) => [{ text: t, callback_data: `MM:${lang}:${key}` }];
  // inside a continent (Africa, Europe, the Americas) and in the world view: only the forecast videos, the place and the settings
  if (['AF', 'EU', 'NA', 'SA', 'OC', 'world'].includes(id)) return { inline_keyboard: [k(X.video, 'video'), k(M.loc, 'loc'), k(M.settings, 'settings')] };
  // 18.12.2026 (the owner): two buttons a row, in the order of time (now → 15 days), then by use; «My city · Settings» always last (ISO 9241-14: grouping and sequencing)
  const p = (a, b) => [...k(...a), ...k(...b)];
  return { inline_keyboard: [k(M.now, 'now'), p([M.today, 'today'], [M.tomorrow, 'tomorrow']), p([M.hourly, 'hourly'], [M.days, 'days']),
    // 22.12.2026 (the owner, ISO 9241-110 / -112): now → today → tomorrow → by the hour → 15 days → radar and maps → month → hazards → my city / settings;
    // the three radar buttons are one «📡 Радар» (72 h, 7 days, the world · cyclones inside); every submenu ends with «⬅️ Назад | 🏠 Главное меню»
    [{ text: RHBTN[lang] || RHBTN.ru, callback_data: `RH:${lang}` }, ...k(M.maps, 'maps')],
    [{ text: FDBTN[lang] || FDBTN.ru, callback_data: `FD:${lang}` }, ...k(M.alerts, 'alerts')], p([M.loc, 'loc'], [M.settings, 'settings'])] };
}
const SUBM = {  // the small menus behind the big buttons
  ru: { fc: '🌤 <b>Прогноз</b> — что показать?', mtnair: '🏔 <b>Горы и воздух</b>', settings: '⚙️ <b>Настройки</b>', week: '📆 Неделя по дням', photo: '🖼 График на 15 дней (фото)', country: '🌍 Страна и континент', remind: '⏰ Присылать прогноз на 15 дней каждый день' },
  uz: { fc: '🌤 <b>Prognoz</b> — nimani ko‘rsatay?', mtnair: '🏔 <b>Tog‘lar va havo</b>', settings: '⚙️ <b>Sozlamalar</b>', week: '📆 Hafta kunma-kun', photo: '🖼 15 kunlik grafik (rasm)', country: '🌍 Davlat va qit’a', remind: '⏰ 15 kunlik prognozni har kuni yuborish' },
  en: { fc: '🌤 <b>Forecast</b> — what shall I show?', mtnair: '🏔 <b>Mountains and air</b>', settings: '⚙️ <b>Settings</b>', week: '📆 A week day by day', photo: '🖼 15-day chart (picture)', country: '🌍 Country and continent', remind: '⏰ Send the 15-day forecast every day' } };
// 🗺 Maps: the screens that were in the old main menu, behind one button (every button is an action that already exists)
const MAPSX = { ru: { t: '🗺 <b>Карты</b> — что открыть?', tmr: '🗺 Карта на завтра', tmp: '🌡 Карта температуры' }, uz: { t: '🗺 <b>Xaritalar</b> — nimani ochay?', tmr: '🗺 Ertangi xarita', tmp: '🌡 Harorat xaritasi' }, en: { t: '🗺 <b>Maps</b> — what to open?', tmr: '🗺 Tomorrow’s map', tmp: '🌡 Temperature map' } };
// 📊 Reanalysis (ERA5-Land, monthly): the files are made by reanalysis/jobs/run_month.py on GitHub Actions and live in the branch `reanalysis`; the worker only reads index.json, checks, and sends. Hidden until real (non-synthetic) results exist.
const RAX = { ru: { btn: '📊 Реанализ — переанализ прошлого месяца', t: '📊 <b>Реанализ</b> — климатические итоги прошлого месяца\n<i>ERA5-Land · норма 1991–2020</i>\nВыберите территорию:', none: 'Данные реанализа пока не готовы.', uz: 'Узбекистан' }, uz: { btn: '📊 Reanaliz — o‘tgan oyni qayta tahlil', t: '📊 <b>Reanaliz</b> — o‘tgan oyning iqlim yakunlari\n<i>ERA5-Land · me’yor 1991–2020</i>\nHududni tanlang:', none: 'Reanaliz ma’lumotlari hali tayyor emas.', uz: 'O‘zbekiston' }, en: { btn: '📊 Reanalysis — last month re-analysed', t: '📊 <b>Reanalysis</b> — climate summary of last month\n<i>ERA5-Land · normal 1991–2020</i>\nChoose a territory:', none: 'Reanalysis data are not ready yet.', uz: 'Uzbekistan' } };
// 📅 the forecast by decades (forecast/*.py, branch «forecast»): SEAS5 for every decade, EC46 for those it covers in full
const FDX = { ru: { btn: '📅 Прогноз по декадам', t: '📅 <b>Прогноз по декадам</b>\n<i>Ансамблевый прогноз ECMWF · норма ERA5-Land 1991–2020</i>\nВыберите выпуск:', none: 'Прогноз по декадам готовится — загляните чуть позже.', reg: 'Регионы:', all: '🇺🇿 Вся страна' },
  uz: { btn: '📅 O‘n kunliklar prognozi', t: '📅 <b>O‘n kunliklar prognozi</b>\n<i>ECMWF ansambl prognozi · me’yor ERA5-Land 1991–2020</i>\nChiqarilishni tanlang:', none: 'O‘n kunliklar prognozi tayyorlanmoqda — birozdan keyin qarang.', reg: 'Hududlar:', all: '🇺🇿 Butun mamlakat' },
  en: { btn: '📅 Forecast by decades', t: '📅 <b>Forecast by decades</b>\n<i>ECMWF ensemble forecast · normal ERA5-Land 1991–2020</i>\nChoose a release:', none: 'The forecast by decades is being prepared — please look again a bit later.', reg: 'Regions:', all: '🇺🇿 Whole country' } };
const FD_GEN = { ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
const FD_MON = { ru: ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'], uz: ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'], en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
let FD_MEMO = { t: 0, v: null, sha: null };
async function fdIndex(env, chat) {
  if (Date.now() - FD_MEMO.t > 600e3) {
    const b = await ghApi(env, 'branches/forecast').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
    const v = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/index.json`, { signal: AbortSignal.timeout(2500) }).then(r => r.ok ? r.json() : null).catch(() => null) : null;
    FD_MEMO = { t: Date.now(), v, sha };
  }
  const ix = FD_MEMO.v; if (!ix || !Array.isArray(ix.items) || !ix.items.length) return null;
  const items = ix.items.filter(i => !i.synthetic || String(chat) === String(await_admin_cache.v || '')); return items.length ? { items, sha: FD_MEMO.sha } : null;
}
const await_admin_cache = { v: null };
const fdLabel = (i, L) => `${FD_MON[L][i.month - 1]} ${i.year} · ${i.source === 'seas5' ? 'SEAS5' : 'EC46'} (${i.init})`;
const R72BTN = { ru: '📡 Радар · 72 ч', uz: '📡 Radar · 72 soat', en: '📡 Radar · 72 h' };
const FDBTN = { ru: '🗓 Месяц · декады', uz: '🗓 Oy · o‘n kunliklar', en: '🗓 Month · decades' };   // 22.12.2026: 🗓 (📅 is «Today»)
const RHBTN = { ru: '📡 Радар', uz: '📡 Radar', en: '📡 Radar' };
const navRow = (lang, back) => { const N = NAVX[lang] || NAVX.ru; return [{ text: N.back, callback_data: back }, { text: N.home, callback_data: `HM:${lang}` }]; };   // the one navigation row (ISO 9241-110: the same place, the same words)
async function radarHub(env, chat, lang) {   // 22.12.2026: one «📡 Радар» — 72 hours, 7 days, the world in 7 days with the cyclones
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru';
  const T = { ru: ['📡 <b>Радар</b> — что показать?', '📡 72 часа · по 3 часа', '📡 7 дней', '🌍 Мир · 7 дней · циклоны'], uz: ['📡 <b>Radar</b> — nimani ko‘rsatay?', '📡 72 soat · 3 soatlik', '📡 7 kun', '🌍 Dunyo · 7 kun · siklonlar'],
    en: ['📡 <b>Radar</b> — what to show?', '📡 72 hours · 3-hourly', '📡 7 days', '🌍 World · 7 days · cyclones'] }[L];
  return tg(env, 'sendMessage', { chat_id: chat, text: T[0], parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: T[1], callback_data: `MM:${L}:radar` }], [{ text: T[2], callback_data: `R7:${L}` }], [{ text: T[3], callback_data: `GB:${L}` }], navRow(L, `HM:${L}`)] } });
}
const R7BTN = { ru: '📡 Радар · 7 дней', uz: '📡 Radar · 7 kun', en: '📡 Radar · 7 days' };
const GLBTN = { ru: '🌍 Мир · 7 дней', uz: '🌍 Dunyo · 7 kun', en: '🌍 World · 7 days' };
const UDBTN = { ru: '🇺🇿 Узбекистан · 3 дня', uz: '🇺🇿 O‘zbekiston · 3 kun', en: '🇺🇿 Uzbekistan · 3 days' };
const DVBTN = { ru: '🎬 Видео по декадам', uz: '🎬 O‘n kunliklar videosi', en: '🎬 Decades video' };
async function fdMenu(env, chat, lang) {
  await_admin_cache.v = await kv(env, 'admin'); const X = FDX[lang] || FDX.ru, N = NAVX[lang] || NAVX.ru, ix = await fdIndex(env, chat);
  if (!ix) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: { inline_keyboard: [[{ text: DVBTN[lang] || DVBTN.ru, callback_data: `DQ:${lang}` }]] } });
  const rows = ix.items.sort((a, b) => (a.year * 12 + a.month) - (b.year * 12 + b.month) || (a.source === 'ec46' ? -1 : 1)).map(i => [{ text: fdLabel(i, lang), callback_data: `FD:${lang}:${i.key}` }]);
  rows.unshift([{ text: { ru: '🎬 Видео · 3 декады · температура, осадки, снег', uz: '🎬 Video · 3 dekada · harorat, yog‘in, qor', en: '🎬 Video · 3 decades · temperature, rain, snow' }[lang] || '🎬 Video', callback_data: `DQ:${lang}` }]);
  rows.push([{ text: N.back, callback_data: `VM:${lang}:UZ` }, { text: N.home, callback_data: `HM:${lang}` }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: X.t, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows, pairs: 'rd' } });
}
async function fdSend(env, chat, lang, key, rid) {
  await_admin_cache.v = await kv(env, 'admin'); const X = FDX[lang] || FDX.ru, N = NAVX[lang] || NAVX.ru, L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', ix = await fdIndex(env, chat), it = ix && ix.items.find(i => i.key === key);
  if (!it) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const base = `https://raw.githubusercontent.com/${REPO}/${ix.sha}/`, fc = await fetch(base + it.json, { signal: AbortSignal.timeout(4000) }).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!fc) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const regs = fc.territories.filter(t => t.id !== 'UZ').sort((a, b) => regRank(a.name.en, a.name.ru, a.name.uz) - regRank(b.name.en, b.name.ru, b.name.uz));
  const sh = t => regShort({ name: t.name }, L);
  const kb = [[{ text: X.all, callback_data: `FD:${lang}:${key}:UZ` }]]; for (let i = 0; i < regs.length; i += 2) kb.push(regs.slice(i, i + 2).map(t => ({ text: sh(t), callback_data: `FD:${lang}:${key}:${t.id}` })));
  const dn = k => L === 'en' ? `${FD_GEN.en[it.month - 1].slice(0, 3)} ${+fc.decades[k - 1].start.slice(8)}–${+fc.decades[k - 1].end.slice(8)}` : `${+fc.decades[k - 1].start.slice(8)}–${+fc.decades[k - 1].end.slice(8)} ${FD_GEN[L][it.month - 1].slice(0, 3)}.`;
  if (it.motion) kb.splice(1, 0, [{ text: { ru: '🌨 Дождь и снег по дням · видео', uz: '🌨 Kunlar bo‘yicha yomg‘ir va qor · video', en: '🌨 Rain and snow day by day · video' }[L], callback_data: `FV:${lang}:${key}:0:d` }]);
  for (const k of (it.media || [])) kb.splice(1, 0, [{ text: `🗺 ${{ ru: 'Карта', uz: 'Xarita', en: 'Map' }[L]} · ${dn(k)}`, callback_data: `FV:${lang}:${key}:${k}:m` }, { text: `🎬 ${{ ru: 'Видео', uz: 'Video', en: 'Video' }[L]} · ${dn(k)}`, callback_data: `FV:${lang}:${key}:${k}:v` }]);
  kb.push([{ text: N.back, callback_data: `FD:${lang}` }, { text: N.home, callback_data: `HM:${lang}` }]);
  const t = fc.territories.find(x => x.id === (rid || 'UZ')) || fc.territories[0], M = fc.meta, mm = { ru: 'мм', uz: 'mm', en: 'mm' }[L], f1 = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1).replace('.', L === 'en' ? '.' : ','), f0 = v => Math.round(v);
  const sig = (d, c) => { const s_ = d[`sig_${c}`], P = d[`prob_${c}`]; if (!s_) return { ru: 'нет явного сигнала', uz: 'aniq signal yo‘q', en: 'no clear signal' }[L];
    const w = c === 't' ? { above: { ru: 'теплее нормы', uz: 'me’yordan iliq', en: 'warmer than normal' }, below: { ru: 'холоднее нормы', uz: 'me’yordan sovuq', en: 'colder than normal' }, near: { ru: 'около нормы', uz: 'me’yor atrofida', en: 'near normal' } }
      : { above: { ru: 'влажнее нормы', uz: 'me’yordan nam', en: 'wetter than normal' }, below: { ru: 'суше нормы', uz: 'me’yordan quruq', en: 'drier than normal' }, near: { ru: 'около нормы', uz: 'me’yor atrofida', en: 'near normal' } };
    return `${w[s_][L]} (${Math.round(P[{ below: 0, near: 1, above: 2 }[s_]] * 100)}%)`; };
  const lines = fc.decades.map((D, k) => { const d = t.decades[k], h = L === 'en' ? `<b>${FD_GEN.en[it.month - 1]} ${+D.start.slice(8)}–${+D.end.slice(8)}</b>` : `<b>${+D.start.slice(8)}–${+D.end.slice(8)} ${FD_GEN[L][it.month - 1]}</b>`; if (!d) return `${h}\n—`;
    return `${h}\n🌡 ${String(Math.round(d.t_med * 10) / 10).replace('.', L === 'en' ? '.' : ',')} °C (${f1(d.t_anom)} °C) · ${sig(d, 't')}\n🌧 ${f0(d.p_med)} ${mm} (${d.p_pct == null ? '—' : f0(d.p_pct) + '%'}) · ${sig(d, 'p')}\n<i>${{ ru: 'разброс P10–P90', uz: 'oraliq P10–P90', en: 'P10–P90 range' }[L]}: ${f1(d.t_p10 - d.t_norm)}…${f1(d.t_p90 - d.t_norm)} °C · ${f0(d.p_p10)}…${f0(d.p_p90)} ${mm}</i>${d.skill_t_r == null ? '' : `\n⚖️ ${({ ru: ['надёжность низкая', 'надёжность средняя', 'надёжность хорошая'], uz: ['ishonchlilik past', 'ishonchlilik o‘rtacha', 'ishonchlilik yaxshi'], en: ['low reliability', 'moderate reliability', 'good reliability'] }[L])[d.skill_t_r < 0.3 ? 0 : d.skill_t_r < 0.5 ? 1 : 2]} (r=${d.skill_t_r.toFixed(2).replace('.', L === 'en' ? '.' : ',')})`}${d.comment && d.comment[L] ? `\n💬 ${esc(d.comment[L])}` : ''}`; });
  const nm = (t.id === 'UZ' ? X.all.replace('🇺🇿 ', '') : sh(t));
  const head = `📅 <b>${FD_MON[L][it.month - 1]} ${it.year} · ${esc(nm)}</b>`, cap = `${head}\n\n${lines.join('\n\n')}`;
  if (!rid || rid === 'UZ') {
    if (cap.length <= 1020) return tg(env, 'sendPhoto', { chat_id: chat, photo: base + `${key}_${L}.png`, caption: cap, parse_mode: 'HTML', reply_markup: { inline_keyboard: kb, pairs: 'rd' } });
    await tg(env, 'sendPhoto', { chat_id: chat, photo: base + `${key}_${L}.png`, caption: head, parse_mode: 'HTML' });
    return tg(env, 'sendMessage', { chat_id: chat, text: lines.join('\n\n'), parse_mode: 'HTML', reply_markup: { inline_keyboard: kb, pairs: 'rd' } });
  }
  return tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', reply_markup: { inline_keyboard: kb, pairs: 'rd' } });
}
async function fdMedia(env, chat, lang, key, k, m) {  // the decade as a map of the regions (album: temperature + precipitation) or as a short video
  const X = FDX[lang] || FDX.ru, N = NAVX[lang] || NAVX.ru, L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', ix = await fdIndex(env, chat), it = ix && ix.items.find(i => i.key === key);
  if (m === 'd' && it && it.motion) return tg(env, 'sendVideo', { chat_id: chat, video: `https://raw.githubusercontent.com/${REPO}/${ix.sha}/${key}_motion_${L}.mp4`, caption: `🌨 ${FD_MON[L][it.month - 1]} ${it.year}`, supports_streaming: true, width: 1920, height: 1080, reply_markup: { inline_keyboard: [[{ text: N.back, callback_data: `FD:${lang}:${key}` }, { text: N.home, callback_data: `HM:${lang}` }]] } });
  if (!it || !(it.media || []).includes(+k)) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const base = `https://raw.githubusercontent.com/${REPO}/${ix.sha}/${key}_d${k}_`, cap = `📅 ${FD_MON[L][it.month - 1]} ${it.year} · ${esc(it.model || '')}`;
  const kb = { inline_keyboard: [[{ text: N.back, callback_data: `FD:${lang}:${key}` }, { text: N.home, callback_data: `HM:${lang}` }]] };
  if (m === 'v') return tg(env, 'sendVideo', { chat_id: chat, video: `${base}${L}.mp4`, caption: cap, parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080, reply_markup: kb });
  await tg(env, 'sendMediaGroup', { chat_id: chat, media: (it.snow ? ['t', 'p', 's'] : ['t', 'p']).map((x, i) => ({ type: 'photo', media: `${base}map_${x}_${L}.png`, ...(i ? {} : { caption: cap, parse_mode: 'HTML' }) })) });
  return tg(env, 'sendMessage', { chat_id: chat, text: '⬆️', reply_markup: kb });
}
let RA_MEMO = { t: 0, v: null };
async function raIndex(env, chat) {
  if (Date.now() - RA_MEMO.t > 600e3) { const v = await fetch(`https://raw.githubusercontent.com/${REPO}/reanalysis/index.json`, { signal: AbortSignal.timeout(1500) }).then(r => r.ok ? r.json() : null).catch(() => null); RA_MEMO = { t: Date.now(), v }; }  // one cheap read per 10 min per isolate; a slow GitHub never holds the menu
  const ix = RA_MEMO.v;
  if (!ix || !Array.isArray(ix.territories) || !ix.complete) return null;
  if (ix.synthetic && String(chat) !== (await kv(env, 'admin'))) return null;   // test data are never shown to users
  return ix;
}
function raKb(ix, lang) {  // the reanalysis' regions: two in a row, in the official order
  const N = NAVX[lang] || NAVX.ru, rows = [[{ text: `🇺🇿 ${RAX[lang].uz}`, callback_data: `RA:${lang}:UZ` }]];
  const rg = ix.territories.filter(t => t.id !== 'UZ').sort((x, y) => regRank(x.name.en, x.name.ru, x.name.uz) - regRank(y.name.en, y.name.ru, y.name.uz));
  const sh = t => { const n = (t.name[lang] || t.name.ru); return /^(Toshkent viloyati|Ташкентская обл\.|Tashkent Region)$/.test(n) ? { uz: 'Toshkent viloyati', ru: 'Ташкентская обл.', en: 'Tashkent Region' }[lang] || n : n.replace(/ обл\.$| viloyati$| Region$/, '').replace(/^Republic of /, ''); };
  for (let i = 0; i < rg.length; i += 2) rows.push(rg.slice(i, i + 2).map(t => ({ text: sh(t), callback_data: `RA:${lang}:${t.id}` })));
  rows.push([{ text: N.back, callback_data: `FX:${lang}:p` }, { text: N.home, callback_data: `HM:${lang}` }]); return { inline_keyboard: rows, pairs: 'rd' };
}
async function raMenu(env, chat, lang) {
  const ix = await raIndex(env, chat); if (!ix) return tg(env, 'sendMessage', { chat_id: chat, text: RAX[lang].none });
  return tg(env, 'sendMessage', { chat_id: chat, text: RAX[lang].t, parse_mode: 'HTML', reply_markup: raKb(ix, lang) });
}
async function raSend(env, chat, lang, id) {
  const ix = await raIndex(env, chat); if (!ix || !ix.territories.some(t => t.id === id)) return tg(env, 'sendMessage', { chat_id: chat, text: RAX[lang].none });
  const base = `https://raw.githubusercontent.com/${REPO}/reanalysis/`, res = await fetch(base + `${id}.json?t=${Math.floor(Date.now() / 600e3)}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!res || !res.texts || !res.texts[lang]) return tg(env, 'sendMessage', { chat_id: chat, text: RAX[lang].none });
  const imgs = [res.images[`chart_${lang}`], ...(id === 'UZ' ? [res.images[`map_t_${lang}`], res.images[`map_p_${lang}`]] : [])].filter(Boolean);
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
  const T_ = res.texts[lang], cap = (T_.short || '').length <= 1000 ? T_.short : '', rest = cap && T_.full.startsWith(T_.short) ? T_.full.slice(T_.short.length).trim() : T_.full;   // the short analysis under the pictures, the rest (period, source, notice) below with the buttons
  if (imgs.length > 1) await tg(env, 'sendMediaGroup', { chat_id: chat, media: imgs.map((f, i) => ({ type: 'photo', media: base + f + `?v=${(res.updated || '').replace(/\D/g, '')}`, ...(i || !cap ? {} : { caption: cap, parse_mode: 'HTML' }) })) });
  else await tg(env, 'sendPhoto', { chat_id: chat, photo: base + imgs[0] + `?v=${(res.updated || '').replace(/\D/g, '')}`, ...(cap ? { caption: cap, parse_mode: 'HTML' } : {}) });
  const N = NAVX[lang] || NAVX.ru;
  return tg(env, 'sendMessage', { chat_id: chat, text: rest, parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: N.back, callback_data: `RA:${lang}` }, { text: N.home, callback_data: `HM:${lang}` }]] } });
}
// 📡 Radar: two animated 72-hour videos of Central Asia (tools/radar_video.py → branch `radar`: radar_precip_<lang>.mp4, radar_temp_<lang>.mp4, radar.json). The button is shown only when the branch has a build.
const RADAR_CHAN_HOUR = 8, RADAR_CHAN_MIN = 510;  // 08:30  // the channel post: every day from 08:00 Tashkent (once the day's build is on the branch)
const RDX = { ru: { btn: '📡 Радар', t: '📡 <b>Радар</b> — анимированные карты на 72 часа\n<i>Центральная Азия · прогноз ECMWF</i>', p: '🌧 Осадки · 72 часа', tt: '🌡 Температура · 72 часа', none: 'Радар пока не готов — он обновляется после каждого прогноза.', pt: 'Осадки', tm: 'Температура', area: 'Центральная Азия', h: '72 часа', unit: { p: 'сумма за 3 часа, мм', t: 'воздух на 2 м, °C' }, per: 'Период', model: 'Модель', run: 'Запуск', upd: 'Обновлено', tz: 'Asia/Tashkent' },
  uz: { btn: '📡 Radar', t: '📡 <b>Radar</b> — 72 soatlik jonli xaritalar\n<i>Markaziy Osiyo · ECMWF prognozi</i>', p: '🌧 Yog‘in · 72 soat', tt: '🌡 Harorat · 72 soat', none: 'Radar hali tayyor emas — har prognozdan keyin yangilanadi.', pt: 'Yog‘in', tm: 'Harorat', area: 'Markaziy Osiyo', h: '72 soat', unit: { p: '3 soatlik miqdor, mm', t: '2 m balandlikdagi havo, °C' }, per: 'Davr', model: 'Model', run: 'Ishga tushirilgan', upd: 'Yangilandi', tz: 'Asia/Tashkent' },
  en: { btn: '📡 Radar', t: '📡 <b>Radar</b> — animated maps for 72 hours\n<i>Central Asia · ECMWF forecast</i>', p: '🌧 Precipitation · 72 hours', tt: '🌡 Temperature · 72 hours', none: 'The radar is not ready yet — it updates after every forecast.', pt: 'Precipitation', tm: 'Temperature', area: 'Central Asia', h: '72 hours', unit: { p: '3-hour total, mm', t: 'air at 2 m, °C' }, per: 'Period', model: 'Model', run: 'Run', upd: 'Updated', tz: 'Asia/Tashkent' } };
let RADAR_MEMO = { t: 0, v: null };
async function radarInfoW(env) {  // the world radar (branch radarw)
  const b = await ghApi(env, 'branches/radarw').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const meta = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/radar.json`).then(r => r.ok ? r.json() : null).catch(() => null) : null;
  return meta && !meta.synthetic ? { sha, meta, at: b.commit.commit.committer.date } : null;
}
function radarwText(info) {  // the world post's one text: Russian, then Uzbek (each with the cyclones), the notice once
  const m = info.meta, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString(), an = m.analysis || {};
  const blk = L => { const X = RDX[L], a = an[L] || {}, H = { ru: ['Радар · 72 часа · Весь мир', 'Циклоны и антициклоны · 72 часа'], uz: ['Radar · 72 soat · Butun dunyo', 'Siklon va antisiklonlar · 72 soat'] }[L];
    return [`📡 <b>${H[0]}</b>`, `📅 ${X.per}: ${fmtTk(m.start)} — ${fmtTk(end)} (${X.tz})`, '', `🌧 <b>${X.pt}</b>`, esc(a.p || ''), '', `🌡 <b>${X.tm}</b>`, esc(a.t || ''), ...(a.c ? ['', `<b>${H[1]}</b>`, '', esc(a.c)] : [])].join('\n'); };
  return `${blk('ru')}\n\n▬▬▬▬▬▬▬▬▬▬\n\n${blk('uz')}\n\n${DISC_FULL.ru}`.slice(0, 4000);
}
async function radarwFixText(env) {  // once (07.12.2026): today's world text gets the corrected cyclone tracking (edited in place, nothing deleted)
  if (todayTZ() !== '2026-12-07') return; const w = await radarInfoW(env); if (!w || Date.parse(w.at) < Date.parse('2026-12-07T13:50:00Z') || (await kv(env, 'radarw_fix_sha')) === w.sha) return;  // each newer build of today: the text is edited again
  const ids = JSON.parse((await kv(env, `chan_radarw_ids_${todayTZ()}`)) || '[]'), mid = ids[ids.length - 1]; await setKv(env, 'radarw_fix_sha', w.sha); if (!mid) return;
  const r = await tg(env, 'editMessageText', { chat_id: CHAN, message_id: mid, text: sig(radarwText(w), 4096, undefined, true), parse_mode: 'HTML' }); await setKv(env, 'radarw_fix_1207', r.ok ? 'ok' : String(r.description || '?'));
}
async function radarwFix1209(env) {  // once (09.12.2026): today's world post — the album gets the new one-caption text, the separate text message goes
  if (await kv(env, 'radarw_fix_1209')) return; const w = await radarInfoW(env); if (!w || !w.meta.analysis || !w.meta.analysis.uz || !w.meta.analysis.uz.cs) return;
  const ids = JSON.parse((await kv(env, 'chan_radarw_ids_2026-12-09')) || '[]'); await setKv(env, 'radarw_fix_1209', 'run'); if (!ids.length) return;
  await enKeep(env, 'radarw', radarEnglish(w));
  const e = await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: ids[0], caption: radarCaption2(w, 'radarw'), parse_mode: 'HTML', nosig: true });
  let d = 'none'; if (ids.length > 2) { const r = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: ids[ids.length - 1] }); d = r.ok ? 'ok' : r.description; }
  await setKv(env, 'radarw_fix_1209', `caption ${e.ok ? 'ok' : e.description} text ${d}`);
}
async function radarwFix1209b(env) {  // once (09.12.2026): the links of the channel and the bot added to today's world post
  if (await kv(env, 'radarw_fix_1209b')) return; const w = await radarInfoW(env); if (!w || !w.meta.analysis || !w.meta.analysis.uz || !w.meta.analysis.uz.cs) return;
  const ids = JSON.parse((await kv(env, 'chan_radarw_ids_2026-12-09')) || '[]'); await setKv(env, 'radarw_fix_1209b', 'run'); if (!ids.length) return;
  const e = await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: ids[0], caption: radarCaption2(w, 'radarw'), parse_mode: 'HTML', nosig: true });
  await setKv(env, 'radarw_fix_1209b', e.ok ? 'ok' : String(e.description));
}
async function chanRadarW(env, mi, day) {  // 15:00: Radar · 72 h · the whole world — ONE album (the two videos once) and ONE text: Russian, Uzbek, the cyclones, the notice once
  const key = `chan_radarw_${day}`; if (mi < 900 || (await kv(env, key))) return;
  const info = await radarInfoW(env); if (!info || Date.parse(info.at) < Date.parse(day + 'T00:00:00Z') - TZ * 3600e3) return; await setKv(env, key, '1');
  const m = info.meta;
  await keepRadarW(env, info);
  const media = ['precip', 'temp'].map((w, i) => ({ type: 'video', media: `https://raw.githubusercontent.com/${REPO}/${info.sha}/radar_${w}_uz.mp4`, width: m.width || 1920, height: m.height || 1080, duration: Math.round(m.duration || 15), supports_streaming: true,
    ...(i ? {} : { caption: radarCaption2(info, 'radarw'), parse_mode: 'HTML' }) }));
  const r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media, nosig: true }); if (!r.ok) { console.log('chan radarw', r.description); await setKv(env, key, ''); return; }
  await setKv(env, `chan_radarw_ids_${day}`, JSON.stringify((r.result || []).map(x => x.message_id)));
  if (r.result && r.result[0]) await radarBtns(env, r.result[0].message_id, 'radarw');
}
async function radarwRedo(env) {  // once (07.12.2026): today's first world post (two albums, two texts) is removed and posted again in the new form
  if (await kv(env, 'radarw_redo_1207')) return;
  const w = await radarInfoW(env); if (!w || Date.parse(w.at) < Date.parse('2026-12-07T13:23:00Z')) return;  // wait for the build with the new cyclone text
  await setKv(env, 'radarw_redo_1207', 'run');
  const admin = await kv(env, 'admin'); const m = await tg(env, 'sendMessage', { chat_id: CHAN, text: '.', disable_notification: true, nosig: true }); if (!m.ok) return;
  const N = m.result.message_id; await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: N });
  const del = [], seen = [];
  for (let id = N - 1; id >= N - 10 && del.length < 6; id--) {  // the six messages of the old post: two albums of two videos and two texts — checked one by one before deleting
    const f = admin ? await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true }) : null;
    if (!f || !f.ok) continue; const x = f.result, cap = (x.caption || x.text || '');
    await tg(env, 'deleteMessage', { chat_id: admin, message_id: x.message_id });
    const ok = /Butun dunyo|Весь мир|Siklon va antisiklon|Циклоны и антициклоны/.test(cap) || (x.video && !cap); seen.push(`${id}:${ok ? 'w' : 'x'}`);
    if (!ok) break; del.push(id);
  }
  for (const id of del) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id });
  await setKv(env, 'radarw_redo_1207', `deleted ${del.join(',')} seen ${seen.join(' ')}`);
  if (del.length) await setKv(env, `chan_radarw_${todayTZ()}`, '');  // the next run posts it again, in the new form
}
async function radarInfo(env, fresh = false) {
  if (!fresh && Date.now() - RADAR_MEMO.t < 300e3) return RADAR_MEMO.v;
  const b = await ghApi(env, 'branches/radar').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const meta = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/radar.json`, { signal: AbortSignal.timeout(2500) }).then(r => r.ok ? r.json() : null).catch(() => null) : null;
  RADAR_MEMO = { t: Date.now(), v: meta && !meta.synthetic ? { sha, meta, at: b.commit.commit.committer.date } : null }; return RADAR_MEMO.v;
}
const fmtTk = (iso, withDay = true) => { const d = new Date(Date.parse(iso) + TZ * 3600e3), p = n => String(n).padStart(2, '0'); return `${withDay ? p(d.getUTCDate()) + '.' + p(d.getUTCMonth() + 1) + ' ' : ''}${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`; };
const radarAn = (meta, L, w) => { const a = meta.analysis && meta.analysis[L]; return a && a[w] ? esc(a[w]) : ''; };  // the short analysis computed with the video (regions of Uzbekistan, 72 h)
function radarCap(meta, which, L, builtIso) {
  const X = RDX[L] || RDX.ru, end = new Date(Date.parse(meta.start) + meta.hours * 3600e3).toISOString(), an = radarAn(meta, L, which);
  return `📡 <b>${which === 'p' ? X.pt : X.tm} · ${X.h} · ${X.area}</b>\n${X.unit[which]}\n📅 ${X.per}: ${fmtTk(meta.start)} — ${fmtTk(end)} (${X.tz})${an ? `\n\n💬 ${an}` : ''}`;
}
// the album for the channel and the groups: one caption (an album shows only the first one) with both analyses
// THE CHANNEL'S POST STYLE (docs/post-style.md): ONE post per subject — the media and, under it, one caption: the title once (uz · ru), then a short
// comment in Uzbek, then the same in Russian; English only behind the «🌐 English» button/link (the bot sends it). No second album, no separate text.
async function langKeep(env, key, L, text, videos = []) { await setKv(env, `post_${L}_${key}`, JSON.stringify({ t: String(text || '').slice(0, 3900), v: (videos || []).filter(Boolean) })); }  // the Russian / English version of a channel post: its text and its videos
async function enKeep(env, key, text, video) { await langKeep(env, key, 'en', text, video ? [video] : []); }
async function sendLangPost(env, chat, o) {  // «Русский» / «English» under a channel post: the videos of that language with the text, as one post
  const t = o.t || '', fit = t.replace(/<[^>]+>/g, '').length <= 1024, v = (o.v || []).filter(Boolean);
  if (v.length > 1) { const r = await tg(env, 'sendMediaGroup', { chat_id: chat, nosig: true, media: v.slice(0, 10).map((u, i) => ({ type: 'video', media: u, supports_streaming: true, ...(i === 0 && fit && t ? { caption: t, parse_mode: 'HTML' } : {}) })) }); if (r.ok && (fit || !t)) return r; }
  else if (v.length === 1) { let r = await tg(env, 'sendVideo', { chat_id: chat, video: v[0], supports_streaming: true, nosig: true, ...(fit && t ? { caption: t, parse_mode: 'HTML' } : {}) });
    if (!r.ok && /HTTP URL content|too big|file is too/i.test(r.description || '')) r = await sendBranchVideo(env, chat, v[0], fit ? t : '', null, 'lp_' + v[0].replace(/[^a-z0-9]+/gi, '_').slice(-60));   // 21.12.2026: a film over 20 MB is uploaded
    if (r.ok && (fit || !t)) return r; }
  return tg(env, 'sendMessage', { chat_id: chat, text: t || '—', parse_mode: 'HTML', nosig: true, disable_web_page_preview: true });
}  // the English version of a channel post (and its English video, when there is one)
const EN_BTN = k => ({ text: '🌐 English', url: `https://t.me/ObHavo_ECMWF_bot?start=en_${k}` }), RU_BTN = k => ({ text: '🌐 Русский', url: `https://t.me/ObHavo_ECMWF_bot?start=ru_${k}` });
const BOT_BTN = { text: '🤖 Botda ochish · Открыть в боте', url: 'https://t.me/ObHavo_ECMWF_bot?start=map_uz' };
const BRIEF_KB = { inline_keyboard: [[{ text: '📍 Mening shahrim · Мой город', url: 'https://t.me/ObHavo_ECMWF_bot?start=now_uz' }],  // 18.12.2026: the 07:30 air and mountain posts live here as buttons
  [{ text: '🌫 Havo sifati', url: 'https://t.me/ObHavo_ECMWF_bot?start=air_uz' }, { text: '🏔 Tog‘lar', url: 'https://t.me/ObHavo_ECMWF_bot?start=mtn_uz' }], [{ text: '🌐 Русский', url: 'https://t.me/ObHavo_ECMWF_bot?start=ru_brief' }]] };
const chanKb = (k, rows = []) => ({ inline_keyboard: [...rows, [RU_BTN(k), EN_BTN(k)], [BOT_BTN]] });  // under every channel post: Russian and English (text + video), the bot
const UZMN = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
  RUMN = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
  ENMN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const dUR = d => { const t = new Date(d + 'T12:00:00Z'); return `${t.getUTCDate()}-${UZMN[t.getUTCMonth()]} · ${t.getUTCDate()} ${RUMN[t.getUTCMonth()]}`; };
const dEN = d => { const t = new Date(d + 'T12:00:00Z'); return `${t.getUTCDate()} ${ENMN[t.getUTCMonth()]}`; };
function biCap(c, tail = '') {  // {uz: 'emoji <b>title</b>\nbody', ru: …} → one caption: the title once (uz · ru), the Uzbek text, then the Russian
  const sp = t => { const i = String(t || '').indexOf('\n'); return i < 0 ? [String(t || ''), ''] : [t.slice(0, i), t.slice(i + 1).trim()]; }, [hu, bu] = sp(c.uz), [hr, br] = sp(c.ru);
  return fitCaption(`${hu} · ${hr.replace(/^[^<\p{L}]+/u, '')}`, [bu.split('\n').filter(Boolean), br.split('\n').filter(Boolean)].filter(b => b.length), tail);
}
const LANG_LINE = k => `🌐 <a href="https://t.me/ObHavo_ECMWF_bot?start=ru_${k}">Русский</a> · <a href="https://t.me/ObHavo_ECMWF_bot?start=en_${k}">English</a>`;  // under an album (no buttons there): the other languages as links
const EN_LINK = LANG_LINE;
function fitCaption(head, blocks, tail, max = 960) {  // blocks: [[line, …] per language]; the last lines of each block are dropped until the caption fits
  const vis = t => t.replace(/<[^>]+>/g, '').length, B = blocks.map(b => [...b]);
  let cap = () => [head, ...B.map(b => b.join('\n')), tail].filter(Boolean).join('\n\n');
  while (vis(cap()) > max && B.some(b => b.length > 1)) B.forEach(b => { if (b.length > 1) b.pop(); });  // the same line goes from every language
  return cap();
}
function radarCaption2(info, key, L = 'uz') {  // the radar (the whole world or Central Asia), one language: precipitation, heat, the cyclones
  const m = info.meta, an = m.analysis || {}, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString(), w = m.area === 'world';
  const ttl = { uz: w ? 'Radar · 72 soat · Butun dunyo' : 'Radar · 72 soat · Markaziy Osiyo', ru: w ? 'Радар · 72 часа · Весь мир' : 'Радар · 72 часа · Центральная Азия', en: w ? 'Radar · 72 hours · Whole world' : 'Radar · 72 hours · Central Asia' }[L];
  const one = s_ => String(s_ || '').split('\n').map(x => x.trim()).filter(Boolean);
  const DAY = /^(Dushanba|Seshanba|Chorshanba|Payshanba|Juma|Shanba|Yakshanba|Понедельник|Вторник|Среда|Четверг|Пятница|Суббота|Воскресенье|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)/;
  const a = an[L] || {}, t = one(a.t), tk = [...t.filter(x => !DAY.test(x)), ...t.filter(x => DAY.test(x))];
  const blk = [`🌧 ${esc(one(a.p).join(' '))}`, ...(tk.length ? [`🌡 ${esc(tk[0])}`] : []), ...one(a.cs).map(esc), ...tk.slice(1).map(x => `   ${esc(x)}`)];
  return fitCaption(`📡 <b>${ttl}</b>\n🗓 ${fmtTk(m.start)} → ${fmtTk(end)}`, [blk], '');  // the buttons go in a small message under the album (radarBtns)
}
async function keepRadarW(env, info) { for (const L of ['ru', 'en']) await langKeep(env, 'radarw', L, radarCaption2(info, 'radarw', L), ['precip', 'temp', 'wind'].filter(w => w !== 'wind' || (info.meta.files && info.meta.files[`wind_${L}`])).map(w => `https://raw.githubusercontent.com/${REPO}/${info.sha}/radar_${w}_${L}.mp4`)); }
function radarCaptionCA(info, A, L = 'uz') {  // 08:30 the radar of Central Asia, one language: the 72 hours in one line, then today in the 14 regions
  const m = info.meta, an = m.analysis || {}, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString();
  const TT = { uz: ['Radar · 72 soat · Markaziy Osiyo', '15 kun', 'Meteogramma · 7 kun'], ru: ['Радар · 72 часа · Центральная Азия', '15 дней', 'Метеограмма · 7 дней'], en: ['Radar · 72 hours · Central Asia', '15 days', 'Meteogram · 7 days'] }[L];
  const sent = String((an[L] || {}).p || '').replace(/\s+/g, ' ').replace(/(?<!\p{L})(sh|v|vil|г|обл|reg)\./gu, '$1․').split(/(?<=\.)\s+/).filter(x => /eng ko|Больше всего|[Qq]or yog|снег|most|snow/i.test(x)).join(' ').replace(/․/g, '.');
  const k = A && A.days ? Math.max(0, A.days.indexOf(todayTZ())) : 0;
  const links = L === 'uz' ? '' : `🎬 <a href="https://t.me/ObHavo_ECMWF_bot?start=p15_${L}">${TT[1]}</a> · 📈 <a href="https://t.me/ObHavo_ECMWF_bot?start=mg_${L}">${TT[2]}</a>`;  // uz: the buttons under the album (radarBtns)
  const build = pct => [`📡 <b>${TT[0]}</b>\n🗓 ${fmtTk(m.start)} → ${fmtTk(end)}`, sent ? `🌧 ${esc(sent)}` : '', regBlock(A, k, L, pct), links].filter(Boolean).join('\n\n');
  const c = build(true); return c.replace(/<[^>]+>/g, '').length + PROMO.length + 3 <= 1024 ? c : build(false);
}
async function radarBtns(env, replyTo, key) {  // an album cannot carry buttons: one short message under it with the button panel
  const ca = key === 'radar', b = (text, k) => ({ text, url: `https://t.me/ObHavo_ECMWF_bot?start=${k}` });
  const rows = [...(ca ? [[b('🎬 15 kunlik prognoz · 3 soatlik', 'p15_uz')], [b('📈 Meteogramma · viloyatlar · 7 kun', 'mg_uz')]] : []), [RU_BTN(key), EN_BTN(key)], [BOT_BTN]];
  return tg(env, 'sendMessage', { chat_id: CHAN, text: ca ? '👆 <b>Batafsil:</b> 15 kunlik video va har bir viloyat uchun meteogramma' : '👆 <b>Boshqa tilda:</b> Русский · English', parse_mode: 'HTML', nosig: true, nopromo: true, disable_notification: true,
    ...(replyTo ? { reply_parameters: { message_id: replyTo } } : {}), reply_markup: { inline_keyboard: rows } });
}
async function keepRadarCA(env, info, A) { for (const L of ['ru', 'en']) await langKeep(env, 'radar', L, radarCaptionCA(info, A, L), ['precip', 'temp', 'wind'].filter(w => w !== 'wind' || (info.meta.files && info.meta.files[`wind_${L}`])).map(w => `https://raw.githubusercontent.com/${REPO}/${info.sha}/radar_${w}_${L}.mp4`)); }
function radarEnglish(info) {
  const m = info.meta, a = (m.analysis || {}).en || {}, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString();
  return [`📡 <b>Radar · 72 hours · ${m.area === 'world' ? 'Whole world' : 'Central Asia'}</b>`, `🗓 ${fmtTk(m.start)} → ${fmtTk(end)} (Asia/Tashkent)`, '', `🌧 ${esc(a.p || '')}`, '', `🌡 ${esc(a.t || '')}`, ...(a.c ? ['', '<b>Cyclones and anticyclones · 72 hours</b>', esc(a.c)] : [])].join('\n');
}
function radarAlbum(info, L) {
  const X = RDX[L] || RDX.ru, m = info.meta, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString();
  const caption = `📡 <b>${X.btn.replace('📡 ', '')} · ${X.h} · ${X.area}</b>\n📅 ${X.per}: ${fmtTk(m.start)} — ${fmtTk(end)} (${X.tz})\n\n🌧 <b>${X.pt}</b>\n${radarAn(m, L, 'p')}\n\n🌡 <b>${X.tm}</b>\n${radarAn(m, L, 't')}`;
  return ['precip', 'temp', 'wind'].filter(w => w !== 'wind' || (m.files && m.files[`wind_${L}`])).map((w, i) => ({ type: 'video', media: `https://raw.githubusercontent.com/${REPO}/${info.sha}/radar_${w}_${L}.mp4`, width: m.width || 1920, height: m.height || 1080, duration: Math.round(m.duration || 15), supports_streaming: true, ...(i ? {} : { caption, parse_mode: 'HTML' }) }));
}
async function radarMenu(env, chat, lang) {
  const X = RDX[lang] || RDX.ru, N = NAVX[lang] || NAVX.ru, info = await radarInfo(env);
  if (!info) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  // 21.12.2026 16:33 (the owner: «радар на 72 часа — весь мир, Европа, Азия и Узбекистан — по осадкам, температуре и ветру»)
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', AR = { uz: ['🇺🇿 O‘zbekiston', '🌍 Dunyo', '🇪🇺 Yevropa', '🌏 Osiyo'], ru: ['🇺🇿 Узбекистан', '🌍 Мир', '🇪🇺 Европа', '🌏 Азия'], en: ['🇺🇿 Uzbekistan', '🌍 World', '🇪🇺 Europe', '🌏 Asia'] }[L];
  const WH = { uz: ['🌧 Yog‘in', '🌡 Harorat', '💨 Shamol'], ru: ['🌧 Осадки', '🌡 Температура', '💨 Ветер'], en: ['🌧 Precip.', '🌡 Temp.', '💨 Wind'] }[L];
  const rows = ['uz', 'world', 'europe', 'asia'].map((a, i) => ['precip', 'temp', 'wind'].map((w, j) => ({ text: `${AR[i].split(' ')[0]} ${WH[j]}`, callback_data: `RW:${L}:${a}:${w}` })));
  const hd = { uz: '📡 <b>Radar · 72 soat</b>\nHudud va qatlamni tanlang:', ru: '📡 <b>Радар · 72 часа</b>\nВыберите область и слой:', en: '📡 <b>Radar · 72 hours</b>\nChoose the area and the layer:' }[L];
  const TT = { uz: '🌍→🇺🇿 ', ru: '🌍→🇺🇿 ', en: '🌍→🇺🇿 ' }[L], tour = ['wx', 'tw', 'wd'].map((p, j) => ({ text: TT + WH[j].split(' ')[1], callback_data: `TU:${L}:${p}` }));   // 21.12.2026 17:50: the 7-day tour films
  return tg(env, 'sendMessage', { chat_id: chat, text: hd + '\n' + AR.join(' · ') + { uz: '\n🌍→🇺🇿 — dunyo → Osiyo → O‘zbekiston, 72 soat', ru: '\n🌍→🇺🇿 — мир → Азия → Узбекистан, 72 часа', en: '\n🌍→🇺🇿 — world → Asia → Uzbekistan, 72 hours' }[L], parse_mode: 'HTML', reply_markup: { inline_keyboard: [...rows, tour, navRow(lang, `RH:${lang}`)], pairs: 'rd' } });
}
async function tourSend(env, chat, lang, p) {   // 21.12.2026 (the owner): one film per layer — the world, then Europe, Asia and Uzbekistan in detail (branch tour)
  const L = ['ru', 'uz'].includes(lang) ? lang : 'ru'; if (!['wx', 'tw', 'wd'].includes(p)) p = 'wx';
  const b = await ghApi(env, 'branches/rtour').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;   // 22.12.2026: the radar tour (rtour.yml) — the world, Asia, Uzbekistan with Tashkent's chart
  if (!sha) return tg(env, 'sendMessage', { chat_id: chat, text: L === 'uz' ? 'Hozircha tayyor emas — birozdan keyin urinib ko‘ring.' : 'Пока не готово — попробуйте чуть позже.' });
  const N = { uz: { wx: '🌧 Yog‘in va bulutlar', tw: '🌡 Harorat', wd: '💨 Shamol' }, ru: { wx: '🌧 Осадки и облака', tw: '🌡 Температура', wd: '💨 Ветер' } }[L];
  const cap = `📡 <b>${N[p]} · ${L === 'uz' ? '72 soat' : '72 часа'}</b>\n${L === 'uz' ? 'Dunyo → Osiyo → O‘zbekiston (pastda — Toshkent dinamikasi)' : 'Мир → Азия → Узбекистан (внизу — динамика по Ташкенту)'}\n<i>ECMWF IFS HRES 0.25°</i>` + (L === 'uz' ? LINKS_UZ : LINKS_RU);
  const kb = { inline_keyboard: [['wx', 'tw', 'wd'].filter(q => q !== p).map(q => ({ text: N[q], callback_data: `TU:${L}:${q}` }))] };
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const X = { wx: 'precip', tw: 'temp', wd: 'wind' }[p];
  return sendBranchVideo(env, chat, `https://raw.githubusercontent.com/${REPO}/${sha}/rtour_${X}_${L}.mp4`, cap, kb, `rtour_${X}_${L}_${sha.slice(0, 7)}.mp4`);
}
async function radar72Send(env, chat, lang, area, which) {   // the 72-h radar of an area: Uzbekistan = the regions board (branch radar, b72/), the world / Europe / Asia (branch radar72w)
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', uzb = area === 'uz', br = uzb ? 'radar' : 'radar72w';
  if (!['uz', 'world', 'europe', 'asia'].includes(area) || !['precip', 'temp', 'wind'].includes(which)) return radarMenu(env, chat, L);
  const b = await ghApi(env, `branches/${br}`).then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  if (!sha) return tg(env, 'sendMessage', { chat_id: chat, text: { uz: 'Hozircha tayyor emas — birozdan keyin urinib ko‘ring.', ru: 'Пока не готово — попробуйте чуть позже.', en: 'Not ready yet — try again a bit later.' }[L] });
  const LV = L === 'en' ? 'ru' : L, f = uzb ? `b72/radar_${which}_${LV}.mp4` : `${area}/radar_${which}_${LV}.mp4`;
  const AR = { uz: { uz: 'O‘zbekiston', world: 'Butun dunyo', europe: 'Yevropa', asia: 'Osiyo' }, ru: { uz: 'Узбекистан', world: 'Весь мир', europe: 'Европа', asia: 'Азия' }, en: { uz: 'Uzbekistan', world: 'The world', europe: 'Europe', asia: 'Asia' } }[L];
  const WH = { uz: { precip: 'Yog‘in', temp: 'Harorat', wind: 'Shamol' }, ru: { precip: 'Осадки', temp: 'Температура', wind: 'Ветер' }, en: { precip: 'Precipitation', temp: 'Temperature', wind: 'Wind' } }[L];
  const cap = `📡 <b>${WH[which]} · 72 ${L === 'uz' ? 'soat' : L === 'ru' ? 'часа' : 'hours'} · ${AR[area]}</b>\n<i>ECMWF IFS · ${L === 'uz' ? 'har 3 soatda' : L === 'ru' ? 'шаг 3 часа' : 'every 3 h'}</i>`;
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const kb = { inline_keyboard: [['precip', 'temp', 'wind'].filter(w => w !== which).map(w => ({ text: WH[w], callback_data: `RW:${L}:${area}:${w}` })), [{ text: '📡 ' + (L === 'uz' ? 'Hududlar' : L === 'ru' ? 'Области' : 'Areas'), callback_data: `RX:${L}` }]] };
  return sendBranchVideo(env, chat, `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, cap, kb, `rw_${area}_${which}_${LV}_${sha.slice(0, 7)}.mp4`);
}
async function radarSend(env, chat, lang, which) {
  const X = RDX[lang] || RDX.ru, N = NAVX[lang] || NAVX.ru, L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru', info = await radarInfo(env, true); which = which === 't' ? 't' : 'p';
  if (!info) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const name = `radar_${which === 'p' ? 'precip' : 'temp'}_${L}.mp4`, key = `rxfid_${which}_${L}_${info.meta.built}`, fid = await kv(env, key);   // the file_id of the finished video is kept: the next tap is instant
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const r = await tg(env, 'sendVideo', { chat_id: chat, video: fid || `https://raw.githubusercontent.com/${REPO}/${info.sha}/${name}`, supports_streaming: true, width: info.meta.width || 1920, height: info.meta.height || 1080, duration: Math.round(info.meta.duration || 15), caption: radarCap(info.meta, which, L, info.meta.built), parse_mode: 'HTML',
    reply_markup: { inline_keyboard: [[{ text: which === 'p' ? X.tt : X.p, callback_data: `RX:${lang}:${which === 'p' ? 't' : 'p'}` }], [{ text: N.back, callback_data: `RX:${lang}` }, { text: N.home, callback_data: `HM:${lang}` }]], pairs: 'rd' } });
  if (r.ok && r.result && r.result.video && !fid) await setKv(env, key, r.result.video.file_id);
  if (!r.ok && fid) await setKv(env, key, '');   // a stale file_id: the next tap sends the file again
  return r;
}
// the channel: one album per language (precipitation + temperature), uz first, then ru; once a day from RADAR_CHAN_HOUR, when the day's build is there
async function radarUzPost(env, info, chat, day, keep) {   // the radar post (Uzbek video + caption, the analysis as a reply); the channel's one keeps the Russian / English versions for the buttons
  // 18:01 (the owner): the video and the text in Uzbek; «Русский» / «English» under the post give the same post in that language (its video, caption, analysis and today's temperatures)
  const m = info.meta, end = new Date(Date.parse(m.start) + m.hours * 3600e3).toISOString(), f = v => (v > 0 ? '+' : '') + String(v).replace('-', '−') + '°';
  const Q = { uz: ['📡 <b>Radar · 72 soat · O‘zbekiston</b>', '👇 Tahlil va bugungi harorat — post ostida', '💬 <b>Tahlil · 72 soat</b>', '🌡 <b>Bugun kun davomida harorat</b> (ertalab 08 · kunduzi 14 · kechqurun 20):', LINKS_UZ],
    ru: ['📡 <b>Радар · 72 часа · Узбекистан</b>', '👇 Анализ и температура на сегодня — под постом', '💬 <b>Анализ · 72 часа</b>', '🌡 <b>Температура сегодня в течение дня</b> (утром 08 · днём 14 · вечером 20):', LINKS_RU],
    en: ['📡 <b>Radar · 72 hours · Uzbekistan</b>', '', '💬 <b>Analysis · 72 hours</b>', '🌡 <b>Temperature today</b> (morning 08 · day 14 · evening 20):', '\n\n📣 Channel: @osmon_obhavo\n🤖 Bot: @ObHavo_ECMWF_bot'] };
  const cap = L => [Q[L][0] + `\n🗓 ${fmtTk(m.start)} → ${fmtTk(end)}`, Q[L][1]].filter(Boolean).join('\n\n') + Q[L][4];
  const body = L => { const an = (m.analysis || {})[L] || (m.analysis || {}).ru || {}, T = m.today && m.today.regions || [];
    const tl = T.map(x => `• ${esc(x[L] || x.ru)}: ${f(x.t[0])} · ${f(x.t[1])} · ${f(x.t[2])}`).join('\n');
    return [Q[L][2], an.p ? `🌧 ${esc(an.p)}` : '', an.t ? `🌡 ${esc(an.t)}` : '', tl ? `${Q[L][3]}\n${tl}` : ''].filter(Boolean).join('\n\n'); };
  const vid = L => `https://raw.githubusercontent.com/${REPO}/${info.sha}/b72/radar_precip_${L}.mp4`;
  if (keep) for (const L of ['ru', 'en']) await langKeep(env, 'radar', L, cap(L).replace(/\n\n👇[^\n]*/, '') + '\n\n' + body(L), [vid(L)]);
  let r = await tg(env, 'sendVideo', { chat_id: chat, video: vid('uz'), caption: cap('uz'), parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080, nosig: true, reply_markup: chanKb('radar') });
  if (!r.ok && /HTTP URL content|too big/i.test(r.description || '')) r = await sendBranchVideo(env, chat, vid('uz'), cap('uz'), chanKb('radar'), `radar_b72_${info.sha.slice(0, 7)}.mp4`);
  if (!r.ok) return r;
  await tg(env, 'sendMessage', { chat_id: chat, text: body('uz').slice(0, 4000), parse_mode: 'HTML', nosig: true, disable_notification: true, disable_web_page_preview: true,
    reply_parameters: { message_id: r.result.message_id } });
  return r;
}
async function chanRadar(env, now, day) {
  const key = `chan_radar2_${day}`; if (now.getUTCHours() * 60 + now.getUTCMinutes() < RADAR_CHAN_MIN) return;
  const info = await radarInfo(env, true); if (!info || !info.meta.analysis || Date.parse(info.at) < Date.parse(day + 'T00:00:00Z') - TZ * 3600e3) return;   // only the video with its analysis, built today
  if (!(await kv(env, key))) {
    await setKv(env, key, '1');
    // 21.12.2026 16:34 (the owner: «это надо убрать … текст анализа в виде комментария под постом и какая температура будет в течение текущего дня»):
    // ONE video — Uzbekistan's regions board (72 h, precipitation) — with a short caption, and the analysis as a reply right under it:
    // the precipitation comment, then today's temperature in the morning / day / evening for the 14 regions
    const r = await radarUzPost(env, info, CHAN, day, true);
    if (!r.ok) { console.log('chan radar', r.description); await specNote(env, `radar_${day}`, `📡 Радар не ушёл в канал: ${r.description}`).catch(() => {}); await setKv(env, key, ''); return; }
  }
  // the groups of the bot: the same album in the group's language, a few groups per tick
  const gk = `radar_g_${day}`, cur = +(await kv(env, gk) || -1e15); if (cur === 1e15) return;
  const gs = (await env.DB.prepare('SELECT chat_id, lang FROM subs WHERE chat_id < 0 AND chat_id <> ?1 AND chat_id > ?2 ORDER BY chat_id LIMIT 6').bind(CHAN, cur).all()).results || [];
  if (!gs.length) { await setKv(env, gk, String(1e15)); return; }
  let last = cur;
  for (const g of gs) { const L = ['ru', 'uz', 'en'].includes(g.lang) ? g.lang : 'uz'; try { await tg(env, 'sendMediaGroup', { chat_id: g.chat_id, media: radarAlbum(info, L), disable_notification: true }); } catch (e) { console.log('radar group', g.chat_id, e && e.message); if (/subrequests/i.test(String(e && e.message))) break; } last = g.chat_id; }
  await setKv(env, gk, String(last));
}
// once: people whose notifications were switched off by the SYSTEM (not by their own «Turn off») get them back: the morning forecast (the section was lost in the clean-ups of old sections) and the weather warnings (switched off when the check «left the channel» failed)
async function restoreNotif(env) {
  const K = 'notif_restore_20261206'; if (await kv(env, K)) return;
  await setKv(env, K, 'run');
  const day = todayTZ(), at = new Date().toISOString();
  const a = await env.DB.prepare("INSERT OR IGNORE INTO notif (chat_id, sec, hour, lang, region, last_day, added) SELECT chat_id, 'brief', 7, lang, COALESCE(NULLIF(country, ''), NULLIF(region, ''), 'UZ'), ?1, ?2 FROM users WHERE notif_on = 1 AND loc_ok = 1 AND lang IS NOT NULL AND lang <> '' AND chat_id > 0").bind(day, at).run();
  const w = await env.DB.prepare('UPDATE watch SET on_ = 1 WHERE on_ = 0 AND lat IS NOT NULL AND chat_id IN (SELECT chat_id FROM users WHERE notif_on = 1 AND loc_ok = 1)').run();
  const na = (a.meta && a.meta.changes) || 0, nw = (w.meta && w.meta.changes) || 0;
  await setKv(env, K, `${at} brief+${na} watch+${nw}`);
  const adm = await kv(env, 'admin'); if (adm) await tg(env, 'sendMessage', { chat_id: adm, text: `🔔 Уведомления возвращены тем, у кого их отключила система (не тем, кто нажал «Отключить» сам): утренний прогноз +${na}, предупреждения о погоде +${nw}.` }).catch(() => {});
}
async function mapsMenu(env, chat, lang, rid) {
  const M = MAPSX[lang] || MAPSX.ru, K = RKS[lang] || RKS.ru, R = RKL[lang] || RKL.ru, uz = ADM.has(rid) ? rid : 'UZ';
  const rows = [[{ text: K.uzb, callback_data: `MA:${lang}:uzb` }, { text: K.world, callback_data: `MA:${lang}:world` }], [{ text: R.regions, callback_data: `MA:${lang}:regions` }, { text: K.mtnair, callback_data: `MA:${lang}:mtnair` }], [{ text: M.tmr, callback_data: `AX:${lang}:${uz}` }, { text: M.tmp, callback_data: `AT:${lang}:${uz}` }], [{ text: (NAVX[lang] || NAVX.ru).home, callback_data: `HM:${lang}` }]];
  return tg(env, 'sendMessage', { chat_id: chat, text: M.t, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
}
async function subMenu(env, chat, lang, rid, which, u) {
  const R = RKL[lang] || RKL.ru, M = SUBM[lang] || SUBM.ru, a = k => ({ text: R[k], callback_data: `MA:${lang}:${k}` });
  const CAP = { UZ: [41.311, 69.279], KZ: [51.169, 71.449], KG: [42.875, 74.612], TJ: [38.56, 68.774], TM: [37.96, 58.326], AZ: [40.41, 49.867], AM: [40.177, 44.513], BY: [53.9, 27.567], MD: [47.011, 28.863], RU: [55.756, 37.617], TR: [39.92, 32.854] };
  const pl = u && u.place ? JSON.parse(u.place) : CAP[rid] || CAP.UZ;
  let rows;
  const tr = `${base(env)}/live.html?r=UZ&l=${lang}&lat=41.311&lon=69.279&traffic=1`, trB = { text: { ru: '🚗 Пробки на карте (Яндекс)', uz: '🚗 Tirbandliklar xaritada (Yandex)', en: '🚗 Traffic on the map (Yandex)' }[lang] || '🚗 Пробки', ...(chat > 0 ? { web_app: { url: tr } } : { url: tr }) };
  if (which === 'uzb') rows = [[a('now')], [{ text: FXT[lang].v, callback_data: `FX:${lang}:v` }, { text: FXT[lang].p, callback_data: `FX:${lang}:p` }], [a('regions'), a('alerts')],
    [{ text: WQB[lang] || WQB.ru, callback_data: `WQ:${lang}` }], [{ text: R.fog, callback_data: `FG:${lang}:UZ` }], [trB]];
  else if (which === 'fc') rows = [[a('now')], [{ text: FXT[lang].v, callback_data: `FX:${lang}:v` }, { text: FXT[lang].p, callback_data: `FX:${lang}:p` }], [a('alerts'), { text: WQB[lang] || WQB.ru, callback_data: `WQ:${lang}` }],
    [{ text: R.fog, callback_data: `FG:${lang}:${rid}` }, { text: '⏰ ' + R.fog.replace(/^\S+\s/, ''), callback_data: `NS:${lang}:fog` }]];
  else if (which === 'mtnair') rows = [[a('mtn'), a('air')], [a('alerts')]];
  else rows = [[{ text: { ru: '🌐 Язык · Til · Language', uz: '🌐 Til · Язык · Language', en: '🌐 Language · Til · Язык' }[lang] || '🌐 Язык', callback_data: `MA:${lang}:langpick` }],
    [{ text: M.country, callback_data: `MA:${lang}:countries` }, a('cities')], [a('daily'), a('notif')], [{ text: WQB[lang] || WQB.ru, callback_data: `WQ:${lang}` }], ...(rid === 'UZ' ? [[a('dyn'), a('accuracy')]] : [[a('accuracy')]]), [a('help'), a('reset')]];
  if (which === 'uzb') return tg(env, 'sendMessage', { chat_id: chat, text: { ru: '🇺🇿 <b>Узбекистан</b> — прогноз, области, предупреждения', uz: '🇺🇿 <b>O‘zbekiston</b> — prognoz, viloyatlar, ogohlantirishlar', en: '🇺🇿 <b>Uzbekistan</b> — forecast, provinces, warnings' }[lang], parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
  return tg(env, 'sendMessage', { chat_id: chat, text: M[which], parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
}
// countries and cities are keyboards too: the chosen one is marked with ✅
function countryRk(lang, cur) {  // the continents first (then the countries, the towns, the regions and districts), the current country as a shortcut
  const X = RKL[lang] || RKL.ru, C = CONT[lang] || CONT.ru;
  const rows = [[{ text: `${FLAG.world} ${NAMES.world[lang]}` }]];  // the continents are inside «The whole world» (worldMenu)
  if (cur && cur !== 'UZ' && NAMES[cur] && FLAG[cur]) rows.unshift([{ text: `✅ ${FLAG[cur]} ${NAMES[cur][lang]}` }]);  // the current country: a shortcut
  rows.unshift([{ text: X.csearch }]);  // the search right after Uzbekistan
  rows.unshift([{ text: `${cur === 'UZ' ? '✅ ' : ''}${FLAG.UZ} ${NAMES.UZ[lang]}` }]);  // Uzbekistan first, one wide button
  rows.unshift([{ text: X.home }]);  // the main menu button is always at the top
  return { keyboard: rows, resize_keyboard: true };
}
/* ---------- continents → countries → towns, regions and districts ---------- */
const WORLD = [["ID","Индонезия","Indonesia","Endonezya","AS"],["MY","Малайзия","Malaysia","Malezya","AS"],["CL","Чили","Chile","Şili","SA"],["BO","Боливия","Bolivia","Bolivya","SA"],["PE","Перу","Peru","Peru","SA"],["AR","Аргентина","Argentina","Arjantin","SA"],["CY","Кипр","Cyprus","Kıbrıs Cumhuriyeti","AS"],["IN","Индия","India","Hindistan","AS"],["CN","Китайская Народная Республика","People's Republic of China","Çin Halk Cumhuriyeti","AS"],["IL","Израиль","Israel","İsrail","AS"],["PS","Палестина","Palestine","Filistin","AS"],["LB","Ливан","Lebanon","Lübnan","AS"],["ET","Эфиопия","Ethiopia","Etiyopya","AF"],["SS","Южный Судан","South Sudan","Güney Sudan","AF"],["SO","Сомали","Somalia","Somali","AF"],["KE","Кения","Kenya","Kenya","AF"],["MW","Малави","Malawi","Malavi","AF"],["TZ","Танзания","Tanzania","Tanzanya","AF"],["SY","Сирия","Syria","Suriye","AS"],["FR","Франция","France","Fransa","EU"],["SR","Суринам","Suriname","Surinam","SA"],["GY","Гайана","Guyana","Guyana","SA"],["KR","Республика Корея","South Korea","Güney Kore","AS"],["KP","КНДР","North Korea","Kuzey Kore","AS"],["MA","Марокко","Morocco","Fas","AF"],["EH","Западная Сахара","Western Sahara","Batı Sahra","AF"],["CR","Коста-Рика","Costa Rica","Kosta Rika","NA"],["NI","Никарагуа","Nicaragua","Nikaragua","NA"],["CG","Республика Конго","Republic of the Congo","Kongo Cumhuriyeti","AF"],["CD","Демократическая Республика Конго","Democratic Republic of the Congo","Demokratik Kongo Cumhuriyeti","AF"],["BT","Бутан","Bhutan","Bhutan","AS"],["UA","Украина","Ukraine","Ukrayna","EU"],["BY","Белоруссия","Belarus","Beyaz Rusya","EU"],["NA","Намибия","Namibia","Namibya","AF"],["ZA","ЮАР","South Africa","Güney Afrika Cumhuriyeti","AF"],["MF","Сен-Мартен","Saint Martin","Saint Martin","NA"],["SX","Синт-Мартен","Sint Maarten","Sint Maarten","NA"],["OM","Оман","Oman","Umman","AS"],["UZ","Узбекистан","Uzbekistan","Özbekistan","AS"],["KZ","Казахстан","Kazakhstan","Kazakistan","AS"],["TJ","Таджикистан","Tajikistan","Tacikistan","AS"],["LT","Литва","Lithuania","Litvanya","EU"],["BR","Бразилия","Brazil","Brezilya","SA"],["UY","Уругвай","Uruguay","Uruguay","SA"],["MN","Монголия","Mongolia","Moğolistan","AS"],["RU","Россия","Russia","Rusya","EU"],["CZ","Чехия","Czech Republic","Çek Cumhuriyeti","EU"],["DE","Германия","Germany","Almanya","EU"],["EE","Эстония","Estonia","Estonya","EU"],["LV","Латвия","Latvia","Letonya","EU"],["NO","Норвегия","Norway","Norveç","EU"],["SE","Швеция","Sweden","İsveç","EU"],["FI","Финляндия","Finland","Finlandiya","EU"],["VN","Вьетнам","Vietnam","Vietnam","AS"],["KH","Камбоджа","Cambodia","Kamboçya","AS"],["LU","Люксембург","Luxembourg","Lüksemburg","EU"],["AE","Объединённые Арабские Эмираты","United Arab Emirates","Birleşik Arap Emirlikleri","AS"],["BE","Бельгия","Belgium","Belçika","EU"],["GE","Грузия","Georgia","Gürcistan","AS"],["MK","Северная Македония","North Macedonia","Kuzey Makedonya","EU"],["AL","Албания","Albania","Arnavutluk","EU"],["AZ","Азербайджан","Azerbaijan","Azerbaycan","AS"],["XK","Республика Косово","Kosovo","Kosova","EU"],["TR","Турция","Turkey","Türkiye","AS"],["ES","Испания","Spain","İspanya","EU"],["LA","Лаос","Laos","Laos","AS"],["KG","Киргизия","Kyrgyzstan","Kırgızistan","AS"],["AM","Армения","Armenia","Ermenistan","AS"],["DK","Дания","Denmark","Danimarka","EU"],["LY","Ливия","Libya","Libya","AF"],["TN","Тунис","Tunisia","Tunus","AF"],["RO","Румыния","Romania","Romanya","EU"],["HU","Венгрия","Hungary","Macaristan","EU"],["SK","Словакия","Slovakia","Slovakya","EU"],["PL","Польша","Poland","Polonya","EU"],["IE","Ирландия","Ireland","İrlanda","EU"],["GB","Великобритания","United Kingdom","Birleşik Krallık","EU"],["GR","Греция","Greece","Yunanistan","EU"],["ZM","Замбия","Zambia","Zambiya","AF"],["SL","Сьерра-Леоне","Sierra Leone","Sierra Leone","AF"],["GN","Гвинея","Guinea","Gine","AF"],["LR","Либерия","Liberia","Liberya","AF"],["CF","Центральноафриканская Республика","Central African Republic","Orta Afrika Cumhuriyeti","AF"],["SD","Судан","Sudan","Sudan","AF"],["DJ","Джибути","Djibouti","Cibuti","AF"],["ER","Эритрея","Eritrea","Eritre","AF"],["AT","Австрия","Austria","Avusturya","EU"],["IQ","Ирак","Iraq","Irak","AS"],["IT","Италия","Italy","İtalya","EU"],["CH","Швейцария","Switzerland","İsviçre","EU"],["IR","Иран","Iran","İran","AS"],["NL","Нидерланды","Netherlands","Hollanda","EU"],["LI","Лихтенштейн","Liechtenstein","Lihtenştayn","EU"],["CI","Кот-д’Ивуар","Ivory Coast","Fildişi Sahili","AF"],["RS","Сербия","Serbia","Sırbistan","EU"],["ML","Мали","Mali","Mali","AF"],["SN","Сенегал","Senegal","Senegal","AF"],["NG","Нигерия","Nigeria","Nijerya","AF"],["BJ","Бенин","Benin","Benin","AF"],["AO","Ангола","Angola","Angola","AF"],["HR","Хорватия","Croatia","Hırvatistan","EU"],["SI","Словения","Slovenia","Slovenya","EU"],["QA","Катар","Qatar","Katar","AS"],["SA","Саудовская Аравия","Saudi Arabia","Suudi Arabistan","AS"],["BW","Ботсвана","Botswana","Botsvana","AF"],["ZW","Зимбабве","Zimbabwe","Zimbabve","AF"],["PK","Пакистан","Pakistan","Pakistan","AS"],["BG","Болгария","Bulgaria","Bulgaristan","EU"],["TH","Таиланд","Thailand","Tayland","AS"],["SM","Сан-Марино","San Marino","San Marino","EU"],["HT","Республика Гаити","Haiti","Haiti","NA"],["DO","Доминиканская Республика","Dominican Republic","Dominik Cumhuriyeti","NA"],["TD","Чад","Chad","Çad","AF"],["KW","Кувейт","Kuwait","Kuveyt","AS"],["SV","Сальвадор","El Salvador","El Salvador","NA"],["GT","Гватемала","Guatemala","Guatemala","NA"],["TL","Восточный Тимор","East Timor","Doğu Timor","AS"],["BN","Бруней","Brunei","Brunei","AS"],["MC","Монако","Monaco","Monako","EU"],["DZ","Алжир","Algeria","Cezayir","AF"],["MZ","Мозамбик","Mozambique","Mozambik","AF"],["SZ","Эсватини","Eswatini","Esvatini","AF"],["BI","Бурунди","Burundi","Burundi","AF"],["RW","Руанда","Rwanda","Ruanda","AF"],["MM","Мьянма","Myanmar","Myanmar","AS"],["BD","Бангладеш","Bangladesh","Bangladeş","AS"],["AD","Андорра","Andorra","Andorra","EU"],["AF","Афганистан","Afghanistan","Afganistan","AS"],["ME","Черногория","Montenegro","Karadağ","EU"],["BA","Босния и Герцеговина","Bosnia and Herzegovina","Bosna-Hersek","EU"],["UG","Уганда","Uganda","Uganda","AF"],["CU","Куба","Cuba","Küba","NA"],["HN","Гондурас","Honduras","Honduras","NA"],["EC","Эквадор","Ecuador","Ekvador","SA"],["CO","Колумбия","Colombia","Kolombiya","SA"],["PY","Парагвай","Paraguay","Paraguay","SA"],["PT","Португалия","Portugal","Portekiz","EU"],["MD","Молдавия","Moldova","Moldova","EU"],["TM","Туркмения","Turkmenistan","Türkmenistan","AS"],["JO","Иордания","Jordan","Ürdün","AS"],["NP","Непал","Nepal","Nepal","AS"],["LS","Лесото","Lesotho","Lesotho","AF"],["CM","Камерун","Cameroon","Kamerun","AF"],["GA","Габон","Gabon","Gabon","AF"],["NE","Нигер","Niger","Nijer","AF"],["BF","Буркина-Фасо","Burkina Faso","Burkina Faso","AF"],["TG","Того","Togo","Togo","AF"],["GH","Гана","Ghana","Gana","AF"],["GW","Гвинея-Бисау","Guinea-Bissau","Gine-Bissau","AF"],["GI","Гибралтар","Gibraltar","Cebelitarık","EU"],["US","США","United States of America","Amerika Birleşik Devletleri","NA"],["CA","Канада","Canada","Kanada","NA"],["MX","Мексика","Mexico","Meksika","NA"],["BZ","Белиз","Belize","Belize","NA"],["PA","Панама","Panama","Panama","NA"],["VE","Венесуэла","Venezuela","Venezuela","SA"],["EG","Египет","Egypt","Mısır","AF"],["YE","Йемен","Yemen","Yemen","AS"],["MR","Мавритания","Mauritania","Moritanya","AF"],["GQ","Экваториальная Гвинея","Equatorial Guinea","Ekvator Ginesi","AF"],["GM","Гамбия","The Gambia","Gambiya","AF"],["HK","Гонконг","Hong Kong","Hong Kong","AS"],["VA","Ватикан","Vatican City","Vatikan","EU"],["GL","Гренландия","Greenland","Grönland","NA"],["MG","Мадагаскар","Madagascar","Madagaskar","AF"],["PH","Филиппины","Philippines","Filipinler","AS"],["LK","Шри-Ланка","Sri Lanka","Sri Lanka","AS"],["CW","Кюрасао","Curaçao","Curaçao","NA"],["AW","Аруба","Aruba","Aruba","NA"],["BS","Багамские Острова","The Bahamas","Bahamalar","NA"],["TC","Тёркс и Кайкос","Turks and Caicos Islands","Turks ve Caicos Adaları","NA"],["TW","Тайвань","Taiwan","Çin Cumhuriyeti","AS"],["JP","Япония","Japan","Japonya","AS"],["PM","Сен-Пьер и Микелон","Saint Pierre and Miquelon","Saint Pierre ve Miquelon","NA"],["IS","Исландия","Iceland","İzlanda","EU"],["TT","Тринидад и Тобаго","Trinidad and Tobago","Trinidad ve Tobago","NA"],["GD","Гренада","Grenada","Grenada","NA"],["VC","Сент-Винсент и Гренадины","Saint Vincent and the Grenadines","Saint Vincent ve Grenadinler","NA"],["BB","Барбадос","Barbados","Barbados","NA"],["LC","Сент-Люсия","Saint Lucia","Saint Lucia","NA"],["DM","Доминика","Dominica","Dominika","NA"],["UM","Внешние малые острова США","United States Minor Outlying Islands","United States Minor Outlying Islands","NA"],["MS","Монтсеррат","Montserrat","Montserrat","NA"],["AG","Антигуа и Барбуда","Antigua and Barbuda","Antigua ve Barbuda","NA"],["KN","Сент-Китс и Невис","Saint Kitts and Nevis","Saint Kitts ve Nevis","NA"],["VI","Американские Виргинские острова","United States Virgin Islands","ABD Virjin Adaları","NA"],["BL","Сен-Бартелеми","Saint Barthélemy","Saint Barthélemy","NA"],["PR","Пуэрто-Рико","Puerto Rico","Porto Riko","NA"],["AI","Ангилья","Anguilla","Anguilla","NA"],["VG","Британские Виргинские острова","British Virgin Islands","Britanya Virjin Adaları","NA"],["JM","Ямайка","Jamaica","Jamaika","NA"],["KY","острова Кайман","Cayman Islands","Cayman Adaları","NA"],["BM","Бермудские Острова","Bermuda","Bermuda","NA"],["KM","Коморы","Comoros","Komorlar","AF"],["ST","Сан-Томе и Принсипи","São Tomé and Príncipe","São Tomé ve Príncipe","AF"],["CV","Кабо-Верде","Cape Verde","Yeşil Burun Adaları","AF"],["MT","Мальта","Malta","Malta","EU"],["JE","Джерси","Jersey","Jersey","EU"],["GG","Гернси","Guernsey","Guernsey","EU"],["IM","остров Мэн","Isle of Man","Man Adası","EU"],["AX","Аландские острова","Åland","Åland","EU"],["FO","Фарерские острова","Faroe Islands","Faroe Adaları","EU"],["SG","Сингапур","Singapore","Singapur","AS"],["FK","Фолклендские острова","Falkland Islands","Falkland Adaları","SA"],["BH","Бахрейн","Bahrain","Bahreyn","AS"],["MO","Макао","Macau","Makao","AS"]];  // [ISO, ru, en, tr, continent]: Natural Earth countries
const CONT = {
  ru: { AF: '🌍 Африка', AS: '🌏 Азия', EU: '🌍 Европа', NA: '🌎 Северная Америка', SA: '🌎 Южная Америка', pick: '{c} — выберите страну:', whole: '🗺 Весь регион: {n}', towns: '🏙 Города — нажмите, пришлю прогноз:', regs: '🗺 Регионы и районы', noTowns: 'Городов в списке нет — напишите название места или отправьте геолокацию 📍.', back: '⬅️ Континенты', more: 'Ещё ▶', prev: '◀ Назад', menu: '📋 Все разделы страны', page: 'стр. {i}/{n}' },
  uz: { AF: '🌍 Afrika', AS: '🌏 Osiyo', EU: '🌍 Yevropa', NA: '🌎 Shimoliy Amerika', SA: '🌎 Janubiy Amerika', pick: '{c} — davlatni tanlang:', whole: '🗺 Butun hudud: {n}', towns: '🏙 Shaharlar — bosing, prognoz yuboraman:', regs: '🗺 Viloyat va tumanlar', noTowns: 'Ro‘yxatda shahar yo‘q — joy nomini yozing yoki joylashuvni yuboring 📍.', back: '⬅️ Qit’alar', more: 'Yana ▶', prev: '◀ Orqaga', menu: '📋 Davlatning barcha bo‘limlari', page: '{i}/{n}-bet' },
  en: { AF: '🌍 Africa', AS: '🌏 Asia', EU: '🌍 Europe', NA: '🌎 North America', SA: '🌎 South America', pick: '{c} — choose a country:', whole: '🗺 The whole region: {n}', towns: '🏙 Cities — tap one, I will send the forecast:', regs: '🗺 Regions and districts', noTowns: 'No cities on the list — type the name of a place or send your location 📍.', back: '⬅️ Continents', more: 'More ▶', prev: '◀ Back', menu: '📋 All sections of the country', page: 'page {i}/{n}' } };
const CONT_REG = { AF: ['AF'], AS: ['AS', 'cis'], EU: ['EU'], NA: ['NA'], SA: ['SA'] };  // the bot's own maps of a continent
const flagOf = iso => /^[A-Z]{2}$/.test(iso) ? String.fromCodePoint(...[...iso].map(c => 127397 + c.charCodeAt(0))) : '🏳';
const WUZ = {"ID":"Indoneziya","MY":"Malayziya","CL":"Chili","BO":"Boliviya","PE":"Peru","AR":"Argentina","CY":"Kipr","IN":"Hindiston","CN":"Xitoy","IL":"Isroil","PS":"Falastin","LB":"Livan","ET":"Efiopiya","SS":"Janubiy Sudan","SO":"Somali","KE":"Keniya","MW":"Malavi","TZ":"Tanzaniya","SY":"Suriya","FR":"Fransiya","SR":"Surinam","GY":"Gayana","KR":"Janubiy Koreya","KP":"Shimoliy Koreya","MA":"Marokash","EH":"G‘arbiy Sahara","CR":"Kosta-Rika","NI":"Nikaragua","CG":"Kongo Respublikasi","CD":"Kongo DR","BT":"Butan","UA":"Ukraina","BY":"Belarus","NA":"Namibiya","ZA":"Janubiy Afrika","MF":"Sen-Marten","SX":"Sint-Marten","OM":"Ummon","UZ":"O‘zbekiston","KZ":"Qozog‘iston","TJ":"Tojikiston","LT":"Litva","BR":"Braziliya","UY":"Urugvay","MN":"Mo‘g‘uliston","RU":"Rossiya","CZ":"Chexiya","DE":"Germaniya","EE":"Estoniya","LV":"Latviya","NO":"Norvegiya","SE":"Shvetsiya","FI":"Finlyandiya","VN":"Vyetnam","KH":"Kambodja","LU":"Lyuksemburg","AE":"Birlashgan Arab Amirliklari","BE":"Belgiya","GE":"Gruziya","MK":"Shimoliy Makedoniya","AL":"Albaniya","AZ":"Ozarbayjon","XK":"Kosovo","TR":"Turkiya","ES":"Ispaniya","LA":"Laos","KG":"Qirg‘iziston","AM":"Armaniston","DK":"Daniya","LY":"Liviya","TN":"Tunis","RO":"Ruminiya","HU":"Vengriya","SK":"Slovakiya","PL":"Polsha","IE":"Irlandiya","GB":"Buyuk Britaniya","GR":"Gretsiya","ZM":"Zambiya","SL":"Syerra-Leone","GN":"Gvineya","LR":"Liberiya","CF":"Markaziy Afrika Respublikasi","SD":"Sudan","DJ":"Jibuti","ER":"Eritreya","AT":"Avstriya","IQ":"Iroq","IT":"Italiya","CH":"Shveytsariya","IR":"Eron","NL":"Niderlandiya","LI":"Lixtenshteyn","CI":"Kot-d‘Ivuar","RS":"Serbiya","ML":"Mali","SN":"Senegal","NG":"Nigeriya","BJ":"Benin","AO":"Angola","HR":"Xorvatiya","SI":"Sloveniya","QA":"Qatar","SA":"Saudiya Arabistoni","BW":"Botsvana","ZW":"Zimbabve","PK":"Pokiston","BG":"Bolgariya","TH":"Tailand","SM":"San-Marino","HT":"Gaiti","DO":"Dominikana","TD":"Chad","KW":"Quvayt","SV":"Salvador","GT":"Gvatemala","TL":"Sharqiy Timor","BN":"Bruney","MC":"Monako","DZ":"Jazoir","MZ":"Mozambik","SZ":"Esvatini","BI":"Burundi","RW":"Ruanda","MM":"Myanma","BD":"Bangladesh","AD":"Andorra","AF":"Afg‘oniston","ME":"Chernogoriya","BA":"Bosniya va Gertsegovina","UG":"Uganda","CU":"Kuba","HN":"Gonduras","EC":"Ekvador","CO":"Kolumbiya","PY":"Paragvay","PT":"Portugaliya","MD":"Moldova","TM":"Turkmaniston","JO":"Iordaniya","NP":"Nepal","LS":"Lesoto","CM":"Kamerun","GA":"Gabon","NE":"Niger","BF":"Burkina-Faso","TG":"Togo","GH":"Gana","GW":"Gvineya-Bisau","GI":"Gibraltar","US":"AQSH","CA":"Kanada","MX":"Meksika","BZ":"Beliz","PA":"Panama","VE":"Venesuela","EG":"Misr","YE":"Yaman","MR":"Mavritaniya","GQ":"Ekvatorial Gvineya","GM":"Gambiya","HK":"Gonkong","VA":"Vatikan","GL":"Grenlandiya","MG":"Madagaskar","PH":"Filippin","LK":"Shri-Lanka","CW":"Kyurasao","AW":"Aruba","BS":"Bagama orollari","TC":"Terks va Kaykos","TW":"Tayvan","JP":"Yaponiya","PM":"Sen-Pyer va Mikelon","IS":"Islandiya","TT":"Trinidad va Tobago","GD":"Grenada","VC":"Sent-Vinsent va Grenadin","BB":"Barbados","LC":"Sent-Lyusiya","DM":"Dominika","UM":"AQSH kichik orollari","MS":"Montserrat","AG":"Antigua va Barbuda","KN":"Sent-Kits va Nevis","VI":"AQSH Virgin orollari","BL":"Sen-Bartelemi","PR":"Puerto-Riko","AI":"Angilya","VG":"Britaniya Virgin orollari","JM":"Yamayka","KY":"Kayman orollari","BM":"Bermud orollari","KM":"Komor orollari","ST":"San-Tome va Prinsipi","CV":"Kabo-Verde","MT":"Malta","JE":"Jersi","GG":"Gernsi","IM":"Men oroli","AX":"Aland orollari","FO":"Farer orollari","SG":"Singapur","FK":"Folklend orollari","BH":"Bahrayn","MO":"Makao"};  // country names in Uzbek (Latin) — the old uz column of WORLD holds Turkish
const wname = (r, lang) => lang === 'ru' ? r[1] : lang === 'uz' ? WUZ[r[0]] || r[2] : r[2];
const contOf = (text, lang) => { const t = text.trim(); for (const l of [lang, 'ru', 'uz', 'en']) for (const [k, v] of Object.entries(CONT[l])) if (['AF', 'AS', 'EU', 'NA', 'SA'].includes(k) && v === t) return k; return null; };
async function sendCountries(env, chat, lang, code, page = 0, edit) {
  const C = CONT[lang] || CONT.ru, PER = 30;
  const CISTURK = new Set(['UZ', 'KZ', 'KG', 'TJ', 'TM', 'AZ', 'AM', 'BY', 'MD', 'RU', 'TR', 'GE', 'UA', 'LT', 'LV', 'EE']);  // inside Asia and Europe: the former USSR and the Turkic world only
  const list = WORLD.filter(r => r[4] === code && ((code !== 'AS' && code !== 'EU') || CISTURK.has(r[0]))).sort((a, b) => wname(a, lang).localeCompare(wname(b, lang), lang));
  const pages = Math.max(1, Math.ceil(list.length / PER)), part = list.slice(page * PER, page * PER + PER), rows = [];
  for (const id of CONT_REG[code] || []) if (NAMES[id]) rows.push([{ text: C.whole.replace('{n}', NAMES[id][lang]), callback_data: `CR:${lang}:${id}`, style: 'primary' }]);
  part.forEach((r, i) => { if (i % 3 === 0) rows.push([]); rows[rows.length - 1].push({ text: `${flagOf(r[0])} ${wname(r, lang)}`.slice(0, 40), callback_data: `CY:${lang}:${r[0]}` }); });
  if (pages > 1) rows.push([...(page > 0 ? [{ text: C.prev, callback_data: `CT:${lang}:${code}:${page - 1}` }] : []), { text: C.page.replace('{i}', page + 1).replace('{n}', pages), callback_data: `CT:${lang}:${code}:${page}` }, ...(page < pages - 1 ? [{ text: C.more, callback_data: `CT:${lang}:${code}:${page + 1}` }] : [])]);
  const text = C.pick.replace('{c}', `<b>${C[code]}</b>`);
  if (edit) return tg(env, 'editMessageText', { chat_id: chat, message_id: edit, text, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
  return tg(env, 'sendMessage', { chat_id: chat, text, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
}
async function sendCountry(env, chat, lang, iso) {
  const C = CONT[lang] || CONT.ru, r = WORLD.find(x => x[0] === iso); if (!r) return;
  let towns = (await places(env)).filter(p => p[4] === iso).sort((a, b) => (b[8] || 0) - (a[8] || 0) || b[7] - a[7]).slice(0, 24); const rows = [];
  if (!towns.length) {  // a small country or territory (Guernsey, Jersey, islands…): its places from the Open-Meteo geocoder
    const lg = lang === 'uz' ? 'uz' : lang === 'en' ? 'en' : 'ru', seen = new Set();
    for (const nm of [r[2], r[1]]) {
      const j = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(nm)}&count=20&language=${lg}&countryCode=${iso}`).then(x => x.ok ? x.json() : null).catch(() => null);
      for (const g of (j && j.results) || []) { const k = `${g.latitude.toFixed(2)},${g.longitude.toFixed(2)}`; if (seen.has(k)) continue; seen.add(k); towns.push([g.name, g.name, g.name, g.name, iso, g.latitude, g.longitude, g.population || 0, 0]); }
      if (towns.length) break;
    }
    if (!towns.length) {  // still nothing: the country's middle from its own map
      const j = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(r[2])}&count=5&language=${lg}`).then(x => x.ok ? x.json() : null).catch(() => null), g = j && j.results && j.results.find(x => x.country_code === iso);
      if (g) towns.push([wname(r, lang), wname(r, lang), r[2], r[1], iso, g.latitude, g.longitude, 0, 0]);
    }
  }
  if (NAMES[iso]) {  // a country with the bot's own maps: remember it, its menu comes on the keyboard
    await saveUser(env, chat, { lang, region: iso });
    rows.push([{ text: C.menu, callback_data: `CR:${lang}:${iso}`, style: 'primary' }]);
  }
  if (ADM.has(iso)) rows.push([{ text: C.regs, callback_data: `RG:${lang}:${iso}`, style: 'success' }]);
  if (towns[0]) rows.push([{ ...phBtn(lang, +towns[0][5], +towns[0][6]), text: `${(PHX[lang] || PHX.ru).btn}: ${pname(towns[0], lang)}` }]);  // the biggest town's 15 days as a chart
  towns.forEach((p, i) => { if (i % 3 === 0) rows.push([]); rows[rows.length - 1].push({ text: pname(p, lang).slice(0, 30), callback_data: `Q:${lang}:${(+p[5]).toFixed(3)}:${(+p[6]).toFixed(3)}` }); });
  rows.push([{ text: C.back, callback_data: `CT:${lang}:${r[4]}:0` }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: `${flagOf(iso)} <b>${esc(wname(r, lang))}</b>\n${towns.length ? C.towns : C.noTowns}`, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
}
const countryOf = text => { const t = text.replace(/^✅ /, ''); for (const id of Object.keys(NAMES)) for (const l of ['uz', 'ru', 'en']) if (t === `${FLAG[id]} ${NAMES[id][l]}`) return id; return null; };
async function cityPicker(env, chat, lang, id, u) {
  const X = RKL[lang] || RKL.ru, C = (await cities(env, id, lang)) || (await cities(env, id, 'ru'));
  const rows = [[{ text: X.loc, request_location: true }]];
  const names = (C ? C.cities.map(c => c.name) : []).slice(0, 30);
  for (const p of await places(env)) {  // more towns of the country, by population, up to 30 buttons
    if (names.length >= 30) break;
    const n = pname(p, lang); if (p[4] === id && n && !names.some(x => norm(x) === norm(n))) names.push(n);
  }
  names.forEach((n, i) => { if (i % 3 === 0) rows.push([]); rows[rows.length - 1].push({ text: n }); });
  rows.push([{ text: X.countries }, { text: X.home }]);
  return tg(env, 'sendMessage', { chat_id: chat, text: `${FLAG[id]} <b>${NAMES[id][lang]}</b> · ${DK[lang].ask}`, parse_mode: 'HTML', reply_markup: { keyboard: rows, resize_keyboard: true, input_field_placeholder: { uz: 'Shahar nomi…', ru: 'Название города…', en: 'City name…' }[lang] } });
}
function menuKb(env, lang, id) { return replyKb(env, lang, id); }
const HK = {
  uz: { home: '🏠 Bosh menyu', reset: '🔄 Qayta boshlash', ask: 'Sozlamalarni o‘chirib, boshidan boshlaymizmi?\nDavlat, saqlangan joy va kunlik prognoz obunasi o‘chiriladi.', yes: '✅ Ha, qayta boshlash', no: '❌ Yo‘q', done: '🔄 Sozlamalar tozalandi. Tilni tanlang:' },
  ru: { home: '🏠 Главная', reset: '🔄 Сбросить', ask: 'Сбросить настройки и начать заново?\nБудут удалены: выбранная страна, сохранённое место и подписка на ежедневный прогноз.', yes: '✅ Да, сбросить', no: '❌ Нет', done: '🔄 Настройки сброшены. Выберите язык:' },
  en: { home: '🏠 Main menu', reset: '🔄 Reset', ask: 'Reset the settings and start over?\nThe chosen country, the saved location and the daily forecast subscription will be deleted.', yes: '✅ Yes, reset', no: '❌ No', done: '🔄 The settings are reset. Choose a language:' } };
const DK = {
  uz: { ask: '15 kunlik prognoz: shaharni tanlang yoki dunyodagi istalgan shahar nomini yozing (masalan: Parij, Dubay)', mine: 'Mening joyim', loc: '📍 Joylashuvni yuborish', other: '🌍 Boshqa davlat', vid: '🎬 Shu shahar videosi', vidC: '🎬 Video 15 kun', more: '🏙 Boshqa shahar', globe: '🌍 Globusda ochish' },
  ru: { ask: 'Прогноз на 15 дней: выберите город или напишите название любого города мира (например: Париж, Дубай)', mine: 'Моё место', loc: '📍 Отправить геолокацию', other: '🌍 Другая страна', vid: '🎬 Видео этого города', vidC: '🎬 Видео на 15 дней', more: '🏙 Другой город', globe: '🌍 Открыть на глобусе' },
  en: { ask: '15-day forecast: choose a city or type the name of any city in the world (e.g. Paris, Dubai)', mine: 'My location', loc: '📍 Send location', other: '🌍 Another country', vid: '🎬 This city’s video', vidC: '🎬 15-day video', more: '🏙 Another city', globe: '🌍 Open on the globe' } };
const helpKb = lang => ({ inline_keyboard: [[{ text: T[lang].pdf, callback_data: `P:${lang}` }, { text: T[lang].adm, callback_data: `M:${lang}` }]] });
// groups and channels cannot open Mini Apps from buttons: plain links
const LIVE = { ru: '🗺 Новая карта: погода на Яндекс Карте · 7 дней', uz: '🗺 Yangi xarita: ob-havo Yandex xaritada · 7 kun', en: '🗺 New map: the weather on Yandex Maps · 7 days' };
// the interactive map: inside Telegram in a private chat (mini app), a plain link in groups (Telegram allows mini-app buttons only in private chats)
const LIVE15 = { ru: '🗺 Интерактивная карта на 15 дней', uz: '🗺 15 kunlik interaktiv xarita', en: '🗺 Interactive 15-day map' };
const liveBtn = (env, lang, id, chat, d15) => { const u = `${SHORT}/live.html?r=${id}&l=${lang}${d15 ? '&m=15' : ''}`;
  return { text: (d15 ? LIVE15 : LIVE)[lang] || (d15 ? LIVE15 : LIVE).ru, ...(chat > 0 ? { web_app: { url: u } } : { url: u }) }; };
// the interactive «where the rain comes from» map and the satellite now (site/moist.html; Uzbekistan, Kazakhstan, Kyrgyzstan)
const MBTN = { ru: ['🗺 Интерактивная карта осадков', '🛰 Онлайн: тучи со спутника'], uz: ['🗺 Interaktiv yog‘in xaritasi', '🛰 Onlayn: sun’iy yo‘ldoshdan bulutlar'], en: ['🗺 Interactive precipitation map', '🛰 Live: clouds from the satellite'] };
const moistBtns = (env, lang, id, chat) => !TRJ.has(id) ? [] : [0, 1].map(k => { const u = `${SHORT}/moist.html?r=${id}&l=${lang === 'uz' ? 'uz' : 'ru'}${k ? '&m=sat' : ''}`;
  return [{ text: (MBTN[lang] || MBTN.ru)[k], ...(chat > 0 ? { web_app: { url: u } } : { url: u }) }]; });
const postKb = (env, lang, id, bot, chat) => ({ inline_keyboard: [...(chat ? [[liveBtn(env, lang, id, chat)], [liveBtn(env, lang, id, chat, true)]] : []), [{ text: T[lang].rep, url: link(env, `prob/${id}/${lang}/prob`) }], ...(bot ? [[{ text: T[lang].bot, url: `https://t.me/${bot}` }]] : [])] });

/* ---------- forecast text ---------- */
function icon(txt) {
  const p = +((txt.match(/(\d+)\s*%/) || [])[1] || 0), snow = /снег|\bqor\b|\bkar\b/i.test(txt);
  if (p >= 60) return snow ? '❄️' : '🌧';
  if (p >= 35) return snow ? '🌨' : '🌦';
  if (/ясно|ochiq havo|açık\./i.test(txt)) return '☀️';
  if (/пасмурно|qalin bulutli|kapalı/i.test(txt)) return '☁️';
  if (/переменная|qisman|parçalı/i.test(txt)) return '⛅';
  if (/облачно|bulutl/i.test(txt)) return '🌥';
  return '⛅';
}
/* ---------- warnings about heavy rain and snow (site/prob/alerts.json, written by prob/render.py) ---------- */
const AX = {  // more kinds of warnings
  uz: { heat: 'kuchli issiq, kunduzi', frost: 'kuchli sovuq, tunda', ice: 'yaxmalak xavfi (muzlagan yo‘llar)', wind: 'kuchli shamol, o‘rtacha', storm: 'momaqaldiroq, jala', dust: 'chang bo‘roni / havo ifloslanishi', ms: 'm/s', title: '⚠️ <b>Ogohlantirish: xavfli ob-havo</b>' },
  ru: { heat: 'сильная жара, днём', frost: 'сильный мороз, ночью', ice: 'гололёд (обледенение дорог)', wind: 'сильный ветер, в среднем', storm: 'гроза, ливень', dust: 'пыльная буря / загрязнение воздуха', ms: 'м/с', title: '⚠️ <b>Предупреждение: опасная погода</b>' },
  en: { heat: 'great heat, by day', frost: 'hard frost, at night', ice: 'ice (frost on the roads)', wind: 'strong wind, mean', storm: 'thunderstorm with heavy rain', dust: 'dust storm / air pollution', ms: 'm/s', title: '⚠️ <b>Warning: dangerous weather</b>' },
};
const AL = {
  uz: { title: '⚠️ <b>Ogohlantirish: kuchli yog‘in</b>', r1: 'kuchli yomg‘ir', r2: 'juda kuchli yomg‘ir', s1: 'kuchli qor', s2: 'juda kuchli qor', mm: 'mm', peak: 'eng kuchli', foot: 'ECMWF (IFS, AIFS) modellari ansambli bo‘yicha. Ehtiyot bo‘ling!', none: '✅ Yaqin 3 kunda kuchli yog‘in kutilmayapti.' },
  ru: { title: '⚠️ <b>Предупреждение: сильные осадки</b>', r1: 'сильный дождь', r2: 'очень сильный дождь', s1: 'сильный снег', s2: 'очень сильный снег', mm: 'мм', peak: 'пик', foot: 'По ансамблю моделей ECMWF, NOAA, DWD, UKMO, CMC. Будьте осторожны!', none: '✅ В ближайшие 3 дня сильных осадков не ожидается.' },
  en: { title: '⚠️ <b>Warning: heavy precipitation</b>', r1: 'heavy rain', r2: 'very heavy rain', s1: 'heavy snow', s2: 'very heavy snow', mm: 'mm', peak: 'heaviest', foot: 'From the ECMWF, NOAA, DWD, UKMO, CMC model ensemble. Take care!', none: '✅ No heavy precipitation expected in the next 3 days.' },
};
async function alertsData(env) {
  const r = await fetch(`${base(env)}/prob/alerts.json?t=${Date.now()}`, { cf: { cacheTtl: 0 } });
  return r.ok ? r.json() : null;
}
function alertText(items, lang) {
  const A = AL[lang] || AL.ru, out = [items.every(i => !i.kind || i.kind === 'rain' || i.kind === 'snow') ? A.title : (AX[lang] || AX.ru).title];
  const regs = [...new Set(items.map(i => i.region))];
  for (const rg of regs) {
    out.push('', `${FLAG[rg] || ''} <b>${esc(NAMES[rg] ? NAMES[rg][lang] : rg)}</b>`);
    for (const i of items.filter(x => x.region === rg).slice(0, 10)) {
      const k = i.kind || (i.snow ? 'snow' : 'rain'), X = AX[lang] || AX.ru, nm = `<b>${esc(i.name[lang] || i.name.ru)}</b> — ${dayLabel(i.date, lang)}`;
      if (k === 'rain' || k === 'snow') { const w = i.snow ? (i.level > 1 ? A.s2 : A.s1) : (i.level > 1 ? A.r2 : A.r1); out.push(`${i.snow ? '❄️' : i.level > 1 ? '⛈' : '🌧'} ${nm}: ${w}, ~${Math.round(i.mm)} ${A.mm} (${i.p} %), ${A.peak} ${i.peak}`); }
      else if (k === 'heat') out.push(`🔥 ${nm}: ${X.heat} ${i.t > 0 ? '+' : ''}${i.t}°`);
      else if (k === 'frost') out.push(`🥶 ${nm}: ${X.frost} ${i.t}°`);
      else if (k === 'ice') out.push(`🧊 ${nm}: ${X.ice}`);
      else if (k === 'wind') out.push(`💨 ${nm}: ${X.wind} ${i.w} ${X.ms}`);
      else if (k === 'dust') out.push(`🌫 ${nm}: ${X.dust} (PM10 ~${i.pm10} µg/m³)`);
      else if (k === 'storm') out.push(`⛈ ${nm}: ${X.storm}${i.peak ? ` (${i.peak})` : ''}, ${i.p}%`);
    }
  }
  out.push('', `<i>${A.foot}</i>`);
  return out.join('\n').slice(0, 4000);
}
// after each update: warn every group and personal subscriber about NEW heavy precipitation in their countries (07–21 h)
async function alertTick(env) {
  if (!env.DB) return; await db(env);
  const hour = new Date(Date.now() + TZ * 3600e3).getUTCHours();
  if (hour < 7 || hour > 21) return;
  const A = await alertsData(env); if (!A || !A.run) return;
  const key = i => `${i.region}|${i.en}|${i.date}|${i.kind || (i.snow ? 's' : 'r')}`;
  if ((await kv(env, 'alert_run')) !== A.run) {  // a new model run: keep only the events we have not warned about yet
    const prev = JSON.parse((await kv(env, 'alert_keys')) || '[]');
    const today = todayTZ();
    await setKv(env, 'alert_new', JSON.stringify(A.items.filter(i => i.date >= today && !prev.includes(key(i)))));
    await setKv(env, 'alert_keys', JSON.stringify([...new Set([...prev.slice(-300), ...A.items.map(key)])]));
    await setKv(env, 'alert_run', A.run);
  }
  const fresh = JSON.parse((await kv(env, 'alert_new')) || '[]');
  const due = (await env.DB.prepare("SELECT * FROM subs WHERE COALESCE(alert_run, '') <> ?1 LIMIT 8").bind(A.run).all()).results;
  const me = due.length && fresh.length ? await tg(env, 'getMe', {}) : null, bot = me && me.ok ? me.result.username : '';
  for (const s of due) {
    const regs = regionsOf(s), items = fresh.filter(i => regs.includes(i.region)); if (!(await canNotify(env, s.chat_id))) { await env.DB.prepare('UPDATE subs SET alert_run = ?2 WHERE chat_id = ?1').bind(s.chat_id, A.run).run(); continue; }
    if (items.length) {
      const r = await tg(env, 'sendMessage', { chat_id: s.chat_id, text: alertText(items, T[s.lang] ? s.lang : 'ru'), parse_mode: 'HTML', reply_markup: postKb(env, T[s.lang] ? s.lang : 'ru', items[0].region, s.type === 'private' ? '' : bot), disable_web_page_preview: true });
      if (!r.ok && /kicked|blocked|deactivated|not a member|chat not found|was deleted/i.test(r.description || '')) { if (s.chat_id > 0) await env.DB.prepare('DELETE FROM subs WHERE chat_id = ?1').bind(s.chat_id).run(); continue; }  // a group is never forgotten because of one error: it stays subscribed and gets the next post
    }
    await env.DB.prepare('UPDATE subs SET alert_run = ?2 WHERE chat_id = ?1').bind(s.chat_id, A.run).run();
  }
}
/* ---------- forecast for any point: the user's location or a searched town (site/prob/pt, prob/points.py) ---------- */
const PT = {
  uz: { locBtn: '📍 Mening joyimdagi ob-havo', locHint: '📍 Pastdagi tugmani bosing — joylashuvingiz bo‘yicha 15 kunlik prognoz.\nYoki shahar nomini yozing, masalan: <i>Namangan</i>', nf: '🔎 Bunday shahar topilmadi. Boshqacha yozib ko‘ring yoki 📍 joylashuvni yuboring.', pick: '🔎 Qaysi biri?', head: '15 kunlik prognoz', none: 'yog‘insiz', rain: 'yomg‘ir', snow: 'qor', ms: 'm/s', mm: 'mm', vid: '🎬 Davlat videosi', src: 'ECMWF, NOAA, DWD, UKMO, CMC ansambli · ~50 km to‘r', far: 'Bu nuqta uchun ma’lumot yo‘q.' },
  ru: { locBtn: '📍 Погода у меня', locHint: '📍 Нажмите кнопку внизу — прогноз на 15 дней для вашего места.\nИли напишите название города, например: <i>Наманган</i>', nf: '🔎 Не нашла такой город. Попробуйте написать иначе или отправьте 📍 геолокацию.', pick: '🔎 Какой из них?', head: 'Прогноз на 15 дней', none: 'без осадков', rain: 'дождь', snow: 'снег', ms: 'м/с', mm: 'мм', vid: '🎬 Видео страны', src: 'Ансамбль ECMWF, NOAA, DWD, UKMO, CMC · сетка ~50 км', far: 'Для этой точки нет данных.' },
  en: { locBtn: '📍 Weather where I am', locHint: '📍 Press the button below — the 15-day forecast for your location.\nOr type a city name, e.g.: <i>London</i>', nf: '🔎 City not found. Try writing it differently or send your 📍 location.', pick: '🔎 Which one?', head: '15-day forecast', none: 'dry', rain: 'rain', snow: 'snow', ms: 'm/s', mm: 'mm', vid: '🎬 Country video', src: 'ECMWF, NOAA, DWD, UKMO, CMC ensemble · ~50 km grid', far: 'No data for this point.' },
};
const PK = {  // words of the point forecast
  ru: { brief: 'Коротко', allDry: 'Все 15 дней без существенных осадков', wetNow: 'Осадки возможны уже сегодня', dryUntil: 'Сухо до {d} включительно',
    wetDays: 'Дней с осадками: {n}; сильнее всего {peak}', snowOn: 'Снег: {d}', cooler: 'Похолодание: днём с {a} до {b} к концу периода', warmer: 'Потепление: днём с {a} до {b} к концу периода',
    steady: 'Без резких перемен температуры: днём от {a} до {b}', frost: 'Заморозки до {t} ({d})', wind: 'Сильный ветер до {w} м/с ({d})', windW: 'ветер',
    dry: 'без осадков', rain: 'дождь', snow: 'снег', next: 'Дальше по дням', cDay: 'День', cT: 'Темп.', cP: 'Осадки', run: 'Расчёт', upd: 'Обновлено', model: 'расчёт моделей',
    note: 'Осадки: вероятность за сутки и среднее количество по ансамблю моделей.', noRain: 'Зонт не понадобится', rainAt: '{w} вероятен {a}–{b} ч (до {p} %)', wear: 'Одежда' },
  uz: { brief: 'Qisqacha', allDry: '15 kun davomida sezilarli yog‘in kutilmaydi', wetNow: 'Bugunoq yog‘in bo‘lishi mumkin', dryUntil: '{d} gacha quruq',
    wetDays: 'Yog‘inli kunlar: {n}; eng kuchlisi {peak}', snowOn: 'Qor: {d}', cooler: 'Sovish: kunduzi {a} dan {b} gacha', warmer: 'Isish: kunduzi {a} dan {b} gacha',
    steady: 'Harorat keskin o‘zgarmaydi: kunduzi {a} … {b}', frost: 'Sovuq {t} gacha ({d})', wind: 'Kuchli shamol {w} m/s gacha ({d})', windW: 'shamol',
    dry: 'yog‘insiz', rain: 'yomg‘ir', snow: 'qor', next: 'Keyingi kunlar', cDay: 'Kun', cT: 'Harorat', cP: 'Yog‘in', run: 'Hisob', upd: 'Yangilandi', model: 'modellar hisobi',
    note: 'Yog‘in: sutkalik ehtimol va modellar ansamblining o‘rtacha miqdori.', noRain: 'Soyabon kerak bo‘lmaydi', rainAt: '{w} ehtimoli {a}–{b} soatlarda ({p} % gacha)', wear: 'Kiyim' },
  en: { brief: 'Summary', allDry: 'No notable precipitation for 15 days', wetNow: 'Precipitation likely from today', dryUntil: 'Dry up to and including {d}',
    wetDays: 'Days with precipitation: {n}; the heaviest {peak}', snowOn: 'Snow: {d}', cooler: 'Cooling: by day {a} → {b}', warmer: 'Warming: by day {a} → {b}',
    steady: 'No sharp change in temperature: by day {a} … {b}', frost: 'Frost {t} ({d})', wind: 'Strong wind {w} m/s ({d})', windW: 'wind',
    dry: 'dry', rain: 'rain', snow: 'snow', next: 'Next days', cDay: 'Day', cT: 'Temperature', cP: 'Precipitation', run: 'Run', upd: 'Updated', model: 'model run',
    note: 'Precipitation: the daily chance and the mean amount of the model ensemble.', noRain: 'No umbrella needed', rainAt: '{w} likely {a}–{b} (up to {p}%)', wear: 'What to wear' },
};
const WEAR = {
  ru: { c: ['зимняя куртка, шапка, перчатки', 'тёплая куртка и шапка', 'куртка или пальто, шарф', 'лёгкая куртка или свитер', 'кофта, вечером лёгкая куртка', 'футболка и лёгкая одежда', 'лёгкая одежда, головной убор, вода'], u: 'зонт', b: 'непромокаемая обувь', w: 'ветровка' },
  uz: { c: ['qishki kurtka, telpak, qo‘lqop', 'issiq kurtka va telpak', 'kurtka yoki palto, sharf', 'yengil kurtka yoki sviter', 'kofta, kechqurun yengil kurtka', 'futbolka, yengil kiyim', 'yengil kiyim, bosh kiyim, suv'], u: 'soyabon', b: 'suv o‘tkazmaydigan poyabzal', w: 'shamoldan himoya kurtka' },
  en: { c: ['winter coat, hat, gloves', 'warm coat and hat', 'coat or jacket, scarf', 'light jacket or sweater', 'cardigan, a light jacket in the evening', 'T-shirt and light clothes', 'light clothes, a hat, water'], u: 'umbrella', b: 'waterproof shoes', w: 'windbreaker' },
};
function wearText(lang, lo, hi, p, snow, w) {
  const W = WEAR[lang] || WEAR.ru, t = (lo + 2 * hi) / 3, k = t <= -10 ? 0 : t <= 0 ? 1 : t <= 8 ? 2 : t <= 15 ? 3 : t <= 22 ? 4 : t <= 28 ? 5 : 6;
  return [W.c[k], ...(p >= 40 ? [snow ? W.b : W.u] : []), ...(w >= 8 ? [W.w] : [])].join(', ');
}
const MK = {  // the main keyboard under the chat: four buttons for everything
  ru: { today: '📅 Сегодня и завтра', d15: '🗓 15 дней', video: '🎬 Видео', more: '⚙️ Меню' },
  uz: { today: '📅 Bugun va ertaga', d15: '🗓 15 kun', video: '🎬 Video', more: '⚙️ Menyu' },
  en: { today: '📅 Today and tomorrow', d15: '🗓 15 days', video: '🎬 Video', more: '⚙️ Menu' },
};
const locOnce = lang => ({ keyboard: [[{ text: PT[lang].locBtn, request_location: true }]], resize_keyboard: true, one_time_keyboard: true });
const FILLER = new Set('погода погоду погоды прогноз в во на для город городе сегодня завтра какая какой ob-havo obhavo havo bugun ertaga shahar shahrida hava durumu bugün yarın için weather in today tomorrow'.split(' '));
// today and tomorrow hour by hour: the country's video with the main city's timing and clothing advice (prob/hourly.py)
// Telegram caches a file by its URL, so every media link carries the hour: a new build is always fetched again
const fresh = () => Math.floor(Date.now() / 3600e3);
// the short line: "🌧 99% ehtimoli bor · ertaga harorat kunduzi +12…+15° kechasi +3…+8° kutilyapti"
function reaction(d, lang, which) {
  if (!d) return '';
  const p = d.p || 0, emo = d.snow && p >= 30 ? '🌨' : d.storm ? '🌧⛈️' : p >= 30 ? '🌧' : p >= 10 ? '🌦' : '☀️';
  const sg = v => (v > 0 ? '+' : '') + v, rng = a => a ? (a[0] === a[1] ? `${sg(a[0])}°` : `${sg(a[0])}…${sg(a[1])}°`) : '';
  const W = { uz: { today: 'bugun', tomorrow: 'ertaga', p: x => x >= 10 ? `${x}% yog‘in ehtimoli bor` : 'yog‘ingarchilik kutilmayapti', t: (w, dd, nn) => `${w} harorat kunduzi ${dd}${nn ? ` kechasi ${nn}` : ''} kutilyapti` },
    ru: { today: 'сегодня', tomorrow: 'завтра', p: x => x >= 10 ? `вероятность осадков ${x}%` : 'осадков не ожидается', t: (w, dd, nn) => `${w} днём ${dd}${nn ? `, ночью ${nn}` : ''}` },
    en: { today: 'today', tomorrow: 'tomorrow', p: x => x >= 10 ? `chance of precipitation ${x}%` : 'no precipitation expected', t: (w, dd, nn) => `${w} by day ${dd}${nn ? `, at night ${nn}` : ''}` } }[lang] || null;
  if (!W) return '';
  return `${emo} ${W.p(p)} · ${W.t(W[which], rng(d.day) || d.range, rng(d.night))}`;
}
// the 2-day video «where the rain comes from», with a window on the person's region when we know it (prob/moisture.py --days 2)
async function moist2Url(env, lang, id, chat, k = null) {
  const L = lang === 'en' ? 'ru' : lang, head = u => fetch(u, { method: 'HEAD' }).then(r => r.ok).catch(() => false);
  if (k == null && chat > 0) {
    const u = await getUser(env, chat), pl = u && u.place ? JSON.parse(u.place) : null;
    if (pl) { const A = await adminData(env, id); if (A) { let best = null, bd = 9e9; for (const a of A.adm1) { const d = (a.c[1] - pl[0]) ** 2 + ((a.c[0] - pl[1]) * Math.cos(pl[0] / 57.3)) ** 2; if (d < bd) { bd = d; best = a.id; } } if (bd < 9) k = best; } }
  }
  for (const u of [...(k != null ? [`${base(env)}/prob/hr/${id}_moist2_${L}_${k}.mp4`] : []), `${base(env)}/prob/hr/${id}_moist2_${L}.mp4`]) if (await head(u)) return `${u}?v=${fresh()}`;
  const nv = await vidUrl(id, L === 'uz' ? 'uz' : 'ru');  // the button says 48 hours: the 2-day video first; the 15-day hourly one only when there is no 2-day video
  return nv ? `${nv}?v=${Math.floor(Date.now() / 1800e3)}` : null;
}
async function sendHourly(env, chat, lang, id) {
  let H = null;
  for (const l of [lang, 'ru', 'uz']) { const r = await fetch(`${base(env)}/prob/hr/${id}_${l}.json`, { cf: { cacheTtl: 600 } }); if (r.ok) { H = await r.json(); break; } }
  if (!H) return sendToday(env, chat, lang, id);
  const K = PK[lang], X = { ru: ['Сегодня', 'Завтра', 'по часам'], uz: ['Bugun', 'Ertaga', 'soatma-soat'], en: ['Today', 'Tomorrow', 'by the hour'] }[lang];
  const part = (lbl, d) => d ? `<b>${lbl}</b> ${d.range}\n☂️ ${d.rain}\n🧥 ${K.wear}: ${d.wear}` : '';
  // where the coming rain or snow of the main city comes from (Uzbekistan, Kazakhstan; prob/trajectory.py)
  const TJ = TRJ.has(id) ? await trajData(env, id) : null, ti = TJ && TJ.items.filter(it => it.city[lang] === H.city || it.city.ru === H.city).sort((a, b) => a.k - b.k)[0];
  const rx = [reaction(H.info.today, lang, 'today'), reaction(H.info.tomorrow, lang, 'tomorrow')].filter(Boolean);
  const cap = [`${FLAG[id] || ''} <b>${esc(NAMES[id][lang])}</b> · ${esc(H.city)} — ${X[0].toLowerCase()} / ${X[1].toLowerCase()} ${X[2]}`, ...(rx.length ? ['', ...rx.map(esc)] : []), '', part(X[0], H.info.today), '', part(X[1], H.info.tomorrow),
    ...(ti ? ['', `🧭 ${esc(ti.text[lang] || ti.text.ru)}`] : [])].join('\n').slice(0, 1024);
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const url = (await moist2Url(env, lang, id, chat)) || `${base(env)}/prob/${H.video}?v=${fresh()}`;  // the 2-day rain video, else the old one
  // the interactive map (a Telegram mini app): touch the map, drag the hours, hear the weather — private chats only
  // (the keyboard under the input field stays as it is; this message carries the mini-app button)
  // groups and channels: only a link to the interactive map (keyboards under the input field and mini-app buttons work in private chats only)
  // three buttons: the map, where the rain comes from, the notification
  const kb = chat > 0 ? { inline_keyboard: [[liveBtn(env, lang, id, chat)], [notifBtn(lang, 'hourly')]] } : { inline_keyboard: [[liveBtn(env, lang, id, chat)]] };
  let r = await tg(env, 'sendVideo', { chat_id: chat, video: url, caption: cap, parse_mode: 'HTML', supports_streaming: true, reply_markup: kb });
  if (!r.ok) { const f = await fetch(url); if (f.ok) { const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', sig(cap)); fd.append('parse_mode', 'HTML'); fd.append('supports_streaming', 'true'); fd.append('reply_markup', JSON.stringify(vertKb(kb))); fd.append('video', new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), `${id}_${lang}.mp4`); r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json(); } }
  if (!r.ok) return tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', reply_markup: kb });
  return r;
}
const MEMO = new Map();  // per-isolate cache: answers stay fast between messages
async function memo(key, ttl, fn) { const m = MEMO.get(key); if (m && Date.now() - m.t < ttl) return m.v; const v = await fn(); if (v) MEMO.set(key, { t: Date.now(), v }); return v; }
const NOPL = new Set(["AQ", "AS", "AU", "CK", "FJ", "FM", "GU", "KI", "MH", "MP", "NC", "NF", "NR", "NU", "NZ", "PF", "PG", "PN", "PW", "SB", "TO", "TV", "VU", "WF", "WS"]);  // Australia, Oceania and Antarctica were taken off the bot (04.12.2026): their towns are not offered
async function places(env) { return (await memo('places', 3600e3, async () => { const r = await fetch(`${base(env)}/prob/places.json`, { cf: { cacheTtl: 3600 } }); return r.ok ? (await r.json()).filter(p => !NOPL.has(p[4])) : null; })) || []; }
const norm = t => String(t || '').toLowerCase().replace(/[‘’ʻʼ`´']/g, "'").replace(/ё/g, 'е').replace(/[^\p{L}\p{N}' -]/gu, '').trim();
const pname = (p, lang) => (lang === 'uz' ? (p[1] ? uzLat(p[1]) : uzLat(p[0]) || p[2]) : lang === 'en' ? p[2] || p[0] : p[0] || p[2]);
async function searchPlaces(env, q) {
  q = norm(q); if (q.length < 2) return [];
  const P = await places(env), hit = [], part = [];
  for (const p of P) {
    const names = [p[0], p[1], p[2], p[3]].map(norm).filter(Boolean);
    if (names.some(n => n === q)) hit.push(p); else if (names.some(n => n.startsWith(q))) part.push(p);
  }
  return [...hit, ...part].slice(0, 8);
}
async function nearestPlace(env, lat, lon, km = 35) {
  let best = null, bd = km;
  for (const p of await places(env)) { const d = Math.hypot((p[5] - lat) * 111, (p[6] - lon) * 111 * Math.cos(lat * Math.PI / 180)); if (d < bd) { bd = d; best = p; } }
  return best;
}
// Uzbek Latin done right: o‘ g‘ with ‘, the other apostrophes ’, Cyrillic letters in Uzbek letters (дж → j), viloyati / tumani in small letters
const C2L = { а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', е: 'e', ё: 'yo', ж: 'j', з: 'z', и: 'i', й: 'y', к: 'k', л: 'l', м: 'm', н: 'n', о: 'o', п: 'p', р: 'r', с: 's', т: 't', у: 'u', ф: 'f', х: 'x', ц: 'ts', ч: 'ch', ш: 'sh', щ: 'sh', ъ: '’', ы: 'i', ь: '', э: 'e', ю: 'yu', я: 'ya', ў: 'o‘', қ: 'q', ғ: 'g‘', ҳ: 'h', ә: 'a', ө: 'o‘', ү: 'u', ң: 'ng', і: 'i', һ: 'h', ұ: 'u' };
function uzLat(t) {
  t = String(t || '').replace(/дж/gi, m => m[0] === 'Д' ? 'Ж' : 'ж');
  let o = '', prev = ' ';
  for (const ch of t) { const lo = ch.toLowerCase(); let r = C2L[lo];
    if (r === undefined) { o += ch; prev = ch; continue; }
    if (lo === 'е' && !/\p{L}/u.test(prev)) r = 'ye';
    if (ch !== lo && r) r = r[0].toUpperCase() + r.slice(1);
    o += r; prev = ch; }
  return o.replace(/([OoGg])['`’ʻʼ´]/g, '$1‘').replace(/(?<=\p{L})['`ʻʼ´](?=\p{L})/gu, '’').replace(/\b(Viloyati|Tumani|Shahri|Shahar)\b/g, w => w.toLowerCase());
}
// what a point on the map is: the village or town, its district and region (OpenStreetMap), else the nearest known place and how far
async function whereIs(env, lat, lon, lang) {
  const ck = `geo:${lang}:${lat.toFixed(3)},${lon.toFixed(3)}`, hit = await kv(env, ck).catch(() => null);  // OpenStreetMap asks for at most one question a second: the answers are kept
  if (hit) return JSON.parse(hit);
  const res = await whereIs0(env, lat, lon, lang); if (res && res.addr) await setKv(env, ck, JSON.stringify(res)).catch(() => {});
  return res;
}
async function whereIs0(env, lat, lon, lang) {
  const L = lang === 'uz' ? 'uz' : lang === 'en' ? 'en' : 'ru';
  try {
    const j = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lon}&zoom=18&addressdetails=1&accept-language=${L}`,
      { headers: { 'user-agent': 'OsmonWeatherBot/1.0 (t.me/ObHavo_ECMWF_bot)' }, signal: AbortSignal.timeout(4000) }).then(r => r.ok ? r.json() : null);
    const a = j && j.address;
    if (a) {
      const spot = a.village || a.town || a.city || a.hamlet || a.suburb || a.municipality || a.neighbourhood || '';
      const dist = a.county || a.city_district || a.district || '', reg = a.state || a.region || '';
      const parts = [spot, dist, reg].filter((v, i, A) => v && A.indexOf(v) === i);
      const fx = lang === 'uz' ? uzLat : v => v, P2 = parts.map(fx);
      const addr = [a.country, reg, dist, spot && spot !== dist ? spot : '', a.road].filter((v, i, A) => v && A.indexOf(v) === i).map(fx).join(', ');
      if (P2.length) return { short: fx(spot || dist || reg), full: P2.join(', '), addr, cc: (a.country_code || '').toUpperCase() };
    }
  } catch (e) { console.log('whereIs', e && e.message); }
  const p = await nearestPlace(env, lat, lon, 80);
  if (p) { const km = Math.round(Math.hypot((p[5] - lat) * 111, (p[6] - lon) * 111 * Math.cos(lat * Math.PI / 180))), nm = pname(p, lang);
    const near = km < 3 ? nm : ({ ru: `${km} км от ${nm}`, uz: `${nm}dan ${km} km`, en: `${km} km from ${nm}` }[lang] || `${km} км от ${nm}`);
    return { short: km < 3 ? nm : near, full: near, cc: p[4] }; }
  return null;
}
// the weather right now (Open-Meteo current conditions: the latest model analysis and nowcast, every 15 minutes)
const WMO = {
  uz: { 0: 'ochiq osmon', 1: 'asosan ochiq', 2: 'qisman bulutli', 3: 'bulutli', 45: 'tuman', 48: 'qirovli tuman', 51: 'mayda yomg‘ir', 53: 'mayda yomg‘ir', 55: 'mayda yomg‘ir', 56: 'muzlovchi yomg‘ir', 57: 'muzlovchi yomg‘ir', 61: 'yengil yomg‘ir', 63: 'yomg‘ir', 65: 'kuchli yomg‘ir', 66: 'muzlovchi yomg‘ir', 67: 'muzlovchi yomg‘ir', 71: 'yengil qor', 73: 'qor', 75: 'kuchli qor', 77: 'qor donalari', 80: 'jala', 81: 'jala', 82: 'kuchli jala', 85: 'qor', 86: 'kuchli qor', 95: 'momaqaldiroq', 96: 'do‘lli momaqaldiroq', 99: 'do‘lli momaqaldiroq' },
  ru: { 0: 'ясно', 1: 'преимущественно ясно', 2: 'переменная облачность', 3: 'пасмурно', 45: 'туман', 48: 'изморозь, туман', 51: 'морось', 53: 'морось', 55: 'сильная морось', 56: 'ледяная морось', 57: 'ледяная морось', 61: 'небольшой дождь', 63: 'дождь', 65: 'сильный дождь', 66: 'ледяной дождь', 67: 'ледяной дождь', 71: 'небольшой снег', 73: 'снег', 75: 'сильный снег', 77: 'снежная крупа', 80: 'ливень', 81: 'ливень', 82: 'сильный ливень', 85: 'снегопад', 86: 'сильный снегопад', 95: 'гроза', 96: 'гроза с градом', 99: 'гроза с градом' },
  en: { 0: 'clear', 1: 'mostly clear', 2: 'partly cloudy', 3: 'overcast', 45: 'fog', 48: 'rime fog', 51: 'drizzle', 53: 'drizzle', 55: 'heavy drizzle', 56: 'freezing drizzle', 57: 'freezing drizzle', 61: 'light rain', 63: 'rain', 65: 'heavy rain', 66: 'freezing rain', 67: 'freezing rain', 71: 'light snow', 73: 'snow', 75: 'heavy snow', 77: 'snow grains', 80: 'showers', 81: 'showers', 82: 'heavy showers', 85: 'snow showers', 86: 'heavy snow showers', 95: 'thunderstorm', 96: 'thunderstorm with hail', 99: 'thunderstorm with hail' } };
const NOWX = { uz: { now: 'Hozir', feels: 'his qilinadi', hum: 'namlik', wind: 'shamol', gust: 'shiddat', ms: 'm/s' }, ru: { now: 'Сейчас', feels: 'ощущается', hum: 'влажность', wind: 'ветер', gust: 'порывы', ms: 'м/с' }, en: { now: 'Now', feels: 'feels like', hum: 'humidity', wind: 'wind', gust: 'gusts', ms: 'm/s' } };
const wmoIcon = (c, day) => c >= 95 ? '⛈' : c >= 85 || (c >= 71 && c <= 77) ? '🌨' : c >= 80 ? '🌦' : c >= 51 ? '🌧' : c >= 45 ? '🌫' : c === 3 ? '☁️' : c === 2 ? '⛅' : day ? '☀️' : '🌙';
// is the point inside the country (UZ, KZ, KG by their boxes, others by the nearest known place of the list)?
const CBOX = { UZ: [55.9, 73.2, 37.1, 45.6], KZ: [46.4, 87.4, 40.5, 55.5], KG: [69.2, 80.3, 39.1, 43.3] };
async function inCountry(env, rid, lat, lon, place) {
  if (!rid || rid === 'world' || !(NAMES[rid] || WORLD.some(w => w[0] === rid))) return true;  // a continent / «all» is no country
  if (CBOX[rid]) { const b = CBOX[rid]; return lon >= b[0] && lon <= b[1] && lat >= b[2] && lat <= b[3]; }
  const np = place || await nearestPlace(env, lat, lon, 300).catch(() => null); return !!np && np[4] === rid;
}
// the saved place is replaced by a viewed point only when there is none yet, or the point is in the country the person has chosen
async function keepPlace(env, chat, lat, lon, place) {
  const u = await getUser(env, chat).catch(() => null); if (!u || !u.region || !u.place) return true;
  return inCountry(env, u.region, lat, lon, place);
}
// 🌡 «Weather today»: ONE text message, a quote — the place, the date, day and night temperature with the weather, the chance of precipitation, the wind; real data (Open-Meteo), the city's own time zone
const TQ = {
  ru: { today: 'Сегодня', day: 'Днём', night: 'Ночью', pr: 'Вероятность осадков', wind: 'Ветер', ms: 'м/с', mo: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], w: { clear: 'ясно', part: 'переменная облачность', cloud: 'облачно', rain: 'дождь', snow: 'снег', storm: 'гроза', fog: 'туман' }, none: 'Не удалось получить прогноз, попробуйте позже.' },
  uz: { today: 'Bugun', day: 'Kunduzi', night: 'Kechasi', pr: 'Yog‘in ehtimoli', wind: 'Shamol', ms: 'm/s', mo: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], w: { clear: 'ochiq', part: 'o‘zgaruvchan bulutli', cloud: 'bulutli', rain: 'yomg‘ir', snow: 'qor', storm: 'momaqaldiroq', fog: 'tuman' }, none: 'Prognozni olib bo‘lmadi, keyinroq urinib ko‘ring.' },
  en: { today: 'Today', day: 'Daytime', night: 'Night', pr: 'Chance of precipitation', wind: 'Wind', ms: 'm/s', mo: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], w: { clear: 'clear', part: 'partly cloudy', cloud: 'cloudy', rain: 'rain', snow: 'snow', storm: 'thunderstorm', fog: 'fog' }, none: 'The forecast could not be loaded, try again later.' } };
const WXI = { clear: '☀️', part: '🌤', cloud: '☁️', rain: '🌧', snow: '❄️', storm: '⛈', fog: '🌫' };
const wxKind = c => c >= 95 ? 'storm' : (c >= 71 && c <= 77) || c === 85 || c === 86 ? 'snow' : (c >= 51 && c <= 67) || (c >= 80 && c <= 82) ? 'rain' : c === 45 || c === 48 ? 'fog' : c === 3 ? 'cloud' : c === 1 || c === 2 ? 'part' : 'clear';
const TQL = l => (l === 'uz' ? 'uz' : 'ru');   // the texts module speaks Russian and Uzbek; English falls back to Russian here (the English texts come with the next stage)
async function todayQuote(env, chat, lang, lat, lon, place, shift = 0) {  // shift 1 = tomorrow
  const X = shift ? { ...(TQ[lang] || TQ.ru), today: { ru: 'Завтра', uz: 'Ertaga', en: 'Tomorrow' }[lang] || 'Завтра' } : (TQ[lang] || TQ.ru);
  const J = await memo(`tq3:${lat.toFixed(2)},${lon.toFixed(2)}`, 15 * 60e3, async () => { try { const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&hourly=temperature_2m,weather_code,precipitation_probability,wind_speed_10m&wind_speed_unit=ms&timezone=auto&forecast_days=3`); return r.ok ? await r.json() : null; } catch (e) { return null; } });
  if (!J || !J.hourly) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const h = J.hourly, off = J.utc_offset_seconds || 0, today = new Date(Date.now() + off * 1000 + shift * 864e5).toISOString().slice(0, 10), nextD = new Date(Date.parse(today + 'T12:00:00Z') + 864e5).toISOString().slice(0, 10);
  const hr = t => +t.slice(11, 13), idx = (f) => h.time.map((t, i) => f(t, hr(t)) ? i : -1).filter(i => i >= 0);
  const dayI = idx((t, H) => t.startsWith(today) && H >= 7 && H <= 20), nightI = idx((t, H) => (t.startsWith(today) && H >= 21) || (t.startsWith(nextD) && H <= 6)), allI = idx(t => t.startsWith(today));
  const dom = I => { const ks = I.map(i => wxKind(h.weather_code[i] || 0)), pr = ['storm', 'snow', 'rain'].filter(k => ks.filter(x => x === k).length >= 2); if (pr.length) return pr[0]; if (ks.filter(x => x === 'fog').length >= 3) return 'fog'; const c = ks.filter(x => x === 'cloud').length / (ks.length || 1), p = ks.filter(x => x === 'part').length / (ks.length || 1); return c > .5 ? 'cloud' : c + p > .5 ? 'part' : 'clear'; };
  const num = (I, key, f) => { const v = I.map(i => h[key][i]).filter(x => x != null); return v.length ? f(...v) : null; }, sg = v => v == null ? '—' : `${v > 0.5 ? '+' : v < -0.5 ? '−' : ''}${Math.abs(Math.round(v))}`;
  const dT = num(dayI, 'temperature_2m', Math.max), nT = num(nightI, 'temperature_2m', Math.min), pp = num(allI, 'precipitation_probability', Math.max), ww = num(dayI.length ? dayI : allI, 'wind_speed_10m', Math.max);
  const dk = dom(dayI), nk = dom(nightI.length ? nightI : dayI), d = new Date(today + 'T12:00:00Z');
  const wh = place ? null : await whereIs(env, lat, lon, lang).catch(() => null), nmP = place ? pname(place, lang) : (wh && wh.short) || `${lat.toFixed(2)}, ${lon.toFixed(2)}`, cn = place && place[4] ? (NAMES[place[4]] ? NAMES[place[4]][lang] : (() => { const w = WORLD.find(x => x[0] === place[4]); return w ? wname(w, lang) : ''; })()) : '';
  const where = cn && !nmP.includes(cn) ? `${nmP}, ${cn}` : nmP;
  // the text: telegram/texts.js (the template, the conclusion, the checks); the numbers are the same as before
  const post = (shift ? TXT.tomorrowPost : TXT.todayPost)({ name: nmP, country: cn && !nmP.includes(cn) ? cn : '', tz: J.timezone }, { date: today, tmax: dT, tmin: nT, kind: dk, nightKind: nk === dk ? undefined : nk, pop: pp, wind: ww },
    { updated: new Date(), models: ['Open-Meteo'] }, TQL(lang), { nowIso: new Date().toISOString() });
  const out = TXT.safeText(post, TQL(lang)); if (out.errors.length) console.log('today post checks:', JSON.stringify(out.errors));
  if (lang === 'en') out.text = `<blockquote>${(() => { const lines = [`📍 ${esc(where)}`, `📅 ${X.today}, ${d.getUTCDate()} ${X.mo[d.getUTCMonth()]}`, `${WXI[dk]} ${X.day}: ${sg(dT)} °C, ${X.w[dk]}`, `${nk === 'clear' ? '🌙' : WXI[nk]} ${X.night}: ${sg(nT)} °C, ${X.w[nk]}`, `🌧️ ${X.pr}: ${pp == null ? '—' : Math.round(pp)}%`, `💨 ${X.wind}: ${ww == null ? '—' : Math.round(ww)} ${X.ms}`]; return lines.join('\n'); })()}</blockquote>`;   // English: the earlier plain quote until the English texts are added
  if (!out.text) return tg(env, 'sendMessage', { chat_id: chat, text: X.none });
  const nr = chat > 0 ? await notifRowFor(env, chat).catch(() => null) : null;
  return tg(env, 'sendMessage', { chat_id: chat, text: out.text, parse_mode: 'HTML', ...(nr ? { reply_markup: { inline_keyboard: [nr] } } : {}) });
}
async function nowWeather(lat, lon) {
  const k = `now:${lat.toFixed(2)},${lon.toFixed(2)}`;
  return memo(k, 10 * 60e3, async () => {
    try {
      const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,wind_gusts_10m,precipitation,snowfall,is_day,uv_index&minutely_15=precipitation,snowfall,weather_code&forecast_minutely_15=24&daily=weather_code,uv_index_max&forecast_days=16&wind_speed_unit=ms&timezone=auto`, { cf: { cacheTtl: 600 } });
      if (!r.ok) return null; const j = await r.json(); const c = j.current || {}; c.m15 = j.minutely_15 || null; c.utc_offset_seconds = j.utc_offset_seconds || 0; c.elev = j.elevation; c.uvmax = j.daily && j.daily.uv_index_max ? j.daily.uv_index_max[0] : null; c.codes = {}; (j.daily && j.daily.time || []).forEach((d, i) => { c.codes[d] = j.daily.weather_code[i]; }); return c;
    } catch (e) { return null; }
  });
}
// the next 6 hours in one line, from the 15-minute forecast: when the rain or snow starts or stops, a thunderstorm
const NCX = { ru: { dry: 'Ближайшие 6 часов без осадков', rs: 'Дождь начнётся через {m}', ss: 'Снег начнётся через {m}', re: 'Дождь идёт, закончится примерно через {m}', se: 'Снег идёт, закончится примерно через {m}', on: 'Осадки — ещё не меньше 6 часов', st: 'гроза около {h}', min: 'мин', hr: 'ч', uv: 'УФ', uvw: ['низкий', 'умеренный', 'высокий', 'очень высокий', 'экстремальный'] },
  uz: { dry: 'Yaqin 6 soatda yog‘in yo‘q', rs: 'Yomg‘ir {m}dan keyin boshlanadi', ss: 'Qor {m}dan keyin boshlanadi', re: 'Yomg‘ir yog‘yapti, taxminan {m}dan keyin to‘xtaydi', se: 'Qor yog‘yapti, taxminan {m}dan keyin to‘xtaydi', on: 'Yog‘in kamida yana 6 soat davom etadi', st: 'soat {h} atrofida momaqaldiroq', min: 'daqiqa', hr: 'soat', uv: 'UB', uvw: ['past', 'o‘rtacha', 'yuqori', 'juda yuqori', 'ekstremal'] },
  en: { dry: 'No precipitation in the next 6 hours', rs: 'Rain will start in {m}', ss: 'Snow will start in {m}', re: 'Raining, should stop in about {m}', se: 'Snowing, should stop in about {m}', on: 'Precipitation for 6 more hours at least', st: 'a thunderstorm around {h}', min: 'min', hr: 'h', uv: 'UV', uvw: ['low', 'moderate', 'high', 'very high', 'extreme'] } };
function nowcast(c, lang) {
  const X = NCX[lang] || NCX.ru, m = c && c.m15; if (!m || !m.precipitation) return '';
  const P = m.precipitation, S = m.snowfall || [], tt = m.time || [], now = Date.now(), off = (c.utc_offset_seconds || 0);
  const t0 = tt.findIndex(t => Date.parse(t + 'Z') - off * 1000 > now - 15 * 60e3); if (t0 < 0) return '';
  const wet = i => (P[i] || 0) >= 0.1, snow = i => (S[i] || 0) > 0, mins = i => Math.max(15, Math.round((Date.parse(tt[i] + 'Z') - off * 1000 - now) / 60e3 / 5) * 5);
  const fm = n => n < 60 ? `${n} ${X.min}` : `${Math.floor(n / 60)} ${X.hr}${n % 60 >= 15 ? ` ${n % 60} ${X.min}` : ''}`;
  let s;
  if (wet(t0) || (c.precipitation || 0) >= 0.1) { let e = t0; while (e < P.length && wet(e)) e++; s = e >= P.length ? X.on : (snow(t0) ? X.se : X.re).replace('{m}', fm(mins(e))); }
  else { const b = P.findIndex((v, i) => i > t0 && v >= 0.1); s = b < 0 ? X.dry : (snow(b) ? X.ss : X.rs).replace('{m}', fm(mins(b))); }
  const st = (m.weather_code || []).findIndex((v, i) => i >= t0 && v >= 95);
  if (st >= 0) s += ` · ⚡ ${X.st.replace('{h}', tt[st].slice(11, 16))}`;
  return s;
}
const uvText = (v, lang) => { if (v == null) return ''; const X = NCX[lang] || NCX.ru, k = v < 3 ? 0 : v < 6 ? 1 : v < 8 ? 2 : v < 11 ? 3 : 4; return `${X.uv} ${Math.round(v)} (${X.uvw[k]})`; };
function nowLine(c, lang) {
  if (!c || c.temperature_2m == null) return '';
  const X = NOWX[lang] || NOWX.ru, f = v => `${v > 0.5 ? '+' : ''}${Math.round(v)}°`.replace(/^-0°$/, '0°');
  const w = (WMO[lang] || WMO.ru)[c.weather_code] || '';
  return `${wmoIcon(c.weather_code, c.is_day)} <b>${X.now}: ${f(c.temperature_2m)}</b>${w ? `, ${w}` : ''}\n      ${X.feels} ${f(c.apparent_temperature)} · ${X.hum} ${Math.round(c.relative_humidity_2m)}% · ${X.wind} ${Math.round(c.wind_speed_10m)} ${X.ms}${c.wind_gusts_10m >= 10 ? ` (${X.gust} ${Math.round(c.wind_gusts_10m)})` : ''}${c.uv_index != null && c.is_day ? ` · ${uvText(c.uv_index, lang)}` : ''}${nowcast(c, lang) ? `\n      🕒 ${nowcast(c, lang)}` : ''}`;
}
const MAPB = { ru: '🗺 Показать на карте (район выделен)', uz: '🗺 Xaritada ko‘rsatish (tuman ajratilgan)', en: '🗺 Show on the map (district marked)' };
async function pointForecast(env, chat, lang, lat, lon, place, kbOver, range) {
  const L = PT[lang];
  if (!(chat > 0) || (await keepPlace(env, chat, lat, lon, place))) await saveUser(env, chat, { place: JSON.stringify([lat, lon]) });  // a forecast looked at in another country (Dubai in the world menu) does not become «my place»
  // the 0.25° tiles of the region first (the same numbers as the videos, city texts and hourly forecast), the 0.5° world tiles elsewhere
  const idx = dir => memo(dir, 600e3, async () => (await fetch(`${base(env)}/prob/${dir}/index.json`, { cf: { cacheTtl: 600 } })).json().catch(() => null));
  let I = null, r = null;
  for (const dir of ['pt25', 'pt']) {
    const J = await idx(dir); if (!J) continue;
    if (J.box && !(lon >= J.box[0] && lon <= J.box[1] - J.d && lat >= J.box[2] + J.d && lat <= J.box[3])) continue;
    if (!J.box && (lat > 80 || lat <= -60)) continue;
    const t = Math.ceil(lat / J.tile) * J.tile, l = Math.floor(lon / J.tile) * J.tile;
    const q = await fetch(`${base(env)}/prob/${dir}/${t}_${l}.bin`, { cf: { cacheTtl: 600 } });
    if (q.ok) { I = J; r = q; break; }
  }
  if (!I) return tg(env, 'sendMessage', { chat_id: chat, text: L.far });
  const top = Math.ceil(lat / I.tile) * I.tile, left = Math.floor(lon / I.tile) * I.tile, n = I.n, S = I.steps.length;
  const B = new Uint8Array(await r.arrayBuffer()), fy = (top - lat) / I.d, fx = (lon - left) / I.d;
  const y0 = Math.min(n - 2, Math.floor(fy)), x0 = Math.min(n - 2, Math.floor(fx)), ay = fy - y0, ax = fx - x0;
  const val = (s, v) => { let sum = 0, w = 0;
    for (const [dy, dx, k] of [[0, 0, (1 - ay) * (1 - ax)], [0, 1, (1 - ay) * ax], [1, 0, ay * (1 - ax)], [1, 1, ay * ax]]) { const b = B[((s * 5 + v) * n + y0 + dy) * n + x0 + dx]; if (b !== 255) { sum += b * k; w += k; } }
    return w ? sum / w : NaN; };
  const TZC = { UZ: 5, KZ: 5, KG: 6, TJ: 5, TM: 5, AZ: 4, AM: 4, GE: 4, TR: 3, BY: 3, MD: 2, UA: 2, AF: 4.5, IR: 3.5, CN: 8, IN: 5.5 };
  const cc = place ? place[4] : (lat > 37 && lat < 45.6 && lon > 56 && lon < 73.2 ? 'UZ' : '');
  const off = TZC[cc] ?? (cc === 'RU' ? Math.max(2, Math.min(12, Math.round(lon / 15))) : Math.max(-11, Math.min(12, Math.round(lon / 15))));
  const run = Date.parse(I.run), days = new Map(), wins = [];
  for (let s = 0; s < S; s++) {
    const mid = new Date(run + (I.steps[s] - I.win[s] / 2 + off) * 3600e3).toISOString().slice(0, 10);
    wins.push({ d: mid, h1: new Date(run + (I.steps[s] - I.win[s] + off) * 3600e3).getUTCHours(), h2: new Date(run + (I.steps[s] + off) * 3600e3).getUTCHours() || 24, p: val(s, 0) / 2.5, t: val(s, 1) / 2 - 60, w: val(s, 3) / 5, c: val(s, 2) / 250 });
    const d = days.get(mid) || { P: 0, T: [], A: 0, C: [], W: 0, wetT: [] };
    const p = val(s, 0) / 2.5, t = val(s, 1) / 2 - 60, c = val(s, 2) / 250, w = val(s, 3) / 5, a = Math.expm1(val(s, 4) / 40);
    if (isFinite(p)) d.P = Math.max(d.P, p); if (isFinite(t)) d.T.push(t); if (isFinite(a)) d.A += a; if (isFinite(c)) d.C.push(c); if (isFinite(w)) d.W = Math.max(d.W, w);
    if (p >= 30 && isFinite(t)) d.wetT.push(t);
    days.set(mid, d);
  }
  const today = new Date(Date.now() + off * 3600e3).toISOString().slice(0, 10), tmrw = new Date(Date.now() + (off + 24) * 3600e3).toISOString().slice(0, 10);
  const f = v => `${v > 0.5 ? '+' : ''}${Math.round(v)}`.replace(/^-0$/, '0'), deg = v => f(v) + '°';
  const K = PK[lang], D = [];
  for (const [d, x] of days) {
    if (d < today || !x.T.length) continue;
    const snow = x.wetT.length ? x.wetT.reduce((a, b) => a + b) / x.wetT.length <= 0.5 : Math.min(...x.T) < -1;
    const cm = x.C.length ? x.C.reduce((a, b) => a + b) / x.C.length : 0, p = Math.round(x.P);
    D.push({ d, lo: Math.min(...x.T), hi: Math.max(...x.T), p, mm: x.A, w: x.W, snow, ic: p >= 60 ? (snow ? '❄️' : '🌧') : p >= 35 ? (snow ? '🌨' : '🌦') : cm > 0.7 ? '☁️' : cm > 0.35 ? '⛅' : '☀️' });
  }
  if (!D.length) return tg(env, 'sendMessage', { chat_id: chat, text: L.far });
  const wd = d => { const t = new Date(d + 'T12:00:00Z'); return `${WD[lang][t.getUTCDay()]} ${String(t.getUTCDate()).padStart(2, '0')}.${String(t.getUTCMonth() + 1).padStart(2, '0')}`; };
  const wet = x => x.p >= 40, pr = x => !wet(x) && x.p < 20 ? K.dry : `${x.snow ? K.snow : K.rain} ${x.p} %${x.mm >= 0.5 ? `, ~${x.mm < 9.5 ? x.mm.toFixed(0) : Math.round(x.mm)} ${L.mm}` : ''}`;
  // short analysis for the reader
  const sum = [], firstWet = D.findIndex(wet), wetDays = D.filter(wet);
  if (firstWet < 0) sum.push(K.allDry);
  else {
    sum.push(firstWet === 0 ? K.wetNow : K.dryUntil.replace('{d}', wd(D[firstWet - 1].d)));
    const peak = wetDays.reduce((a, b) => (b.mm > a.mm || (b.mm === a.mm && b.p > a.p) ? b : a));
    sum.push(K.wetDays.replace('{n}', wetDays.length).replace('{peak}', `${wd(peak.d)} — ${peak.p} %${peak.mm >= 1 ? `, ~${Math.round(peak.mm)} ${L.mm}` : ''}`));
    if (wetDays.some(x => x.snow)) sum.push(K.snowOn.replace('{d}', wetDays.filter(x => x.snow).slice(0, 3).map(x => wd(x.d)).join(', ')));
  }
  const n3 = Math.min(3, D.length), hi0 = D.slice(0, n3).reduce((a, x) => a + x.hi, 0) / n3, hi1 = D.slice(-n3).reduce((a, x) => a + x.hi, 0) / n3;
  if (hi1 - hi0 <= -4) sum.push(K.cooler.replace('{a}', deg(hi0)).replace('{b}', deg(hi1)));
  else if (hi1 - hi0 >= 4) sum.push(K.warmer.replace('{a}', deg(hi0)).replace('{b}', deg(hi1)));
  else sum.push(K.steady.replace('{a}', deg(Math.min(...D.map(x => x.hi)))).replace('{b}', deg(Math.max(...D.map(x => x.hi)))));
  const frost = D.reduce((a, x) => (x.lo < a.lo ? x : a));
  if (frost.lo < 0) sum.push(K.frost.replace('{t}', deg(frost.lo)).replace('{d}', wd(frost.d)));
  const windy = D.reduce((a, x) => (x.w > a.w ? x : a));
  if (isFinite(windy.w) && windy.w >= 10) sum.push(K.wind.replace('{w}', Math.round(windy.w)).replace('{d}', wd(windy.d)));
  // the next days as an aligned table
  const pad = (t, n) => t + ' '.repeat(Math.max(0, n - [...t].length));
  const bar = p => { const k = Math.max(0, Math.min(5, Math.round(p / 20))); return '█'.repeat(k) + '░'.repeat(5 - k); };
  const NW = await nowWeather(lat, lon), nowT = nowLine(NW, lang);
  // one icon per day: rain drops, snow, sun, clouds, and fog or thunder from the day's weather code
  for (const x of D) { const c = NW && NW.codes ? NW.codes[x.d] : null;
    x.ic = c >= 95 && x.p >= 30 ? '⛈' : (c === 45 || c === 48) && x.p < 35 ? '🌫' : x.p >= 35 ? (x.snow ? '❄️' : '💧') : x.ic; }
  // the columns as wide as their longest text; the icon at the end of the line (an emoji's width differs between phones and broke the columns)
  const Dn = D.slice(2), tt = x => `${f(x.lo)}…${f(x.hi)}°`, mmT = x => x.mm >= 0.5 ? `${x.mm < 9.5 ? x.mm.toFixed(0) : Math.round(x.mm)} ${L.mm}` : '';
  const cw = { d: Math.max([...K.cDay].length, ...Dn.map(x => [...wd(x.d)].length)) + 2, t: Math.max([...K.cT].length, ...Dn.map(x => [...tt(x)].length)) + 2, m: Math.max(0, ...Dn.map(x => [...mmT(x)].length)) };
  const rows = Dn.map(x => `${pad(wd(x.d), cw.d)}${pad(tt(x), cw.t)}${bar(x.p)} ${pad(x.p < 20 ? '—' : `${x.p}%`, 4)} ${pad(mmT(x), cw.m)} ${x.ic}`);
  const nm = place ? `${FLAG[place[4]] || '📍'} <b>${esc(pname(place, lang))}</b>` : `📍 <b>${lat.toFixed(2)}, ${lon.toFixed(2)}</b>`;
  const hm = t => { const l = new Date(t + off * 3600e3); return `${String(l.getUTCDate()).padStart(2, '0')}.${String(l.getUTCMonth() + 1).padStart(2, '0')} ${String(l.getUTCHours()).padStart(2, '0')}:${String(l.getUTCMinutes()).padStart(2, '0')}`; };
  const u = I.built ? `${hm(Date.parse(I.built))} · ${K.model} ${hm(run).slice(0, 5)} ${hm(run).slice(6)}` : hm(run);
  const umbr = x => {  // when it rains (3-hour windows of that day)
    const ws = wins.filter(v => v.d === x.d), wet = ws.filter(v => v.p >= 40);
    let r = K.noRain;
    if (wet.length) { const top = wet.reduce((a, b) => (b.p > a.p ? b : a)); let a = top, b = top; const i = ws.indexOf(top);
      for (let j = i - 1; j >= 0 && ws[j].p >= 40; j--) a = ws[j]; for (let j = i + 1; j < ws.length && ws[j].p >= 40; j++) b = ws[j];
      r = K.rainAt.replace('{w}', x.snow ? K.snow : K.rain).replace('{a}', String(a.h1).padStart(2, '0')).replace('{b}', String(b.h2).padStart(2, '0')).replace('{p}', Math.round(top.p)); }
    return r;
  };
  const detail = x => `\n      ☂️ ${umbr(x)}\n      🧥 ${K.wear}: ${wearText(lang, x.lo, x.hi, x.p, x.snow, x.w)}`;
  const day = (x, w) => `${x.ic} <b>${w}</b> · ${wd(x.d)}\n      ${deg(x.lo)}…${deg(x.hi)} · ${pr(x)}${isFinite(x.w) && x.w >= 5 ? ` · ${K.windW} ${Math.round(x.w)} ${L.ms}` : ''}${detail(x)}`;
  if (range === 'todaytxt') {  // 🌡 today's weather as text: the weather now, then today's 3-hour windows of the chosen place
    const X = { ru: { h: 'Сегодня', hh: 'По часам · шаг 3 ч', ms: 'м/с', src: 'ECMWF · NOAA · DWD (мультимодель)', none: 'На сегодня больше окон нет — смотрите завтра: «🗓 15 дней».' },
      uz: { h: 'Bugun', hh: 'Soatma-soat · 3 soatlik qadam', ms: 'm/s', src: 'ECMWF · NOAA · DWD (multimodel)', none: 'Bugun uchun boshqa oraliq yo‘q — ertangi kunni «🗓 15 kun»dan ko‘ring.' },
      en: { h: 'Today', hh: 'By the hour · 3-hour steps', ms: 'm/s', src: 'ECMWF · NOAA · DWD (multimodel)', none: 'No more windows today — see tomorrow in «🗓 15 days».' } }[lang] || {};
    const wh = place ? null : await whereIs(env, lat, lon, lang).catch(() => null), nm = place ? pname(place, lang) : (wh && wh.short) || `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
    const cl = `${Math.abs(lat).toFixed(2)}°${lat >= 0 ? 'N' : 'S'} ${Math.abs(lon).toFixed(2)}°${lon >= 0 ? 'E' : 'W'}`, c = await nowWeather(lat, lon), nl = nowLine(c, lang), hh = v => String(v % 24).padStart(2, '0');
    const hr = new Date(Date.now() + off * 3600e3).getUTCHours(), rows = wins.filter(w => w.d === today && isFinite(w.t) && w.h2 > hr).map(w => {
      const p = Math.round(w.p), snow = w.t <= 0.5, night = w.h1 >= 21 || w.h2 <= 6;
      const ic = p >= 60 ? (snow ? '❄️' : '🌧') : p >= 35 ? (snow ? '🌨' : '🌦') : w.c > 0.7 ? '☁️' : w.c > 0.35 ? '⛅' : night ? '🌙' : '☀️';
      return `${hh(w.h1)}–${hh(w.h2)}  ${ic}  <b>${deg(w.t)}</b>${p >= 20 ? ` · ${p}%` : ''}${isFinite(w.w) && w.w >= 1 ? ` · 💨 ${Math.round(w.w)} ${X.ms}` : ''}`; });
    const out = [`📍 <b>${esc(nm)}</b>`, `<i>${cl}</i>`, '', nl, '', `<b>${X.h}, ${dayLabel(today, lang)}</b> · ${X.hh}`, rows.length ? `<blockquote>${rows.join('\n')}</blockquote>` : X.none, '', `<i>${X.src}</i>`].filter(v => v != null);
    return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n').slice(0, 4000), parse_mode: 'HTML', reply_markup: { inline_keyboard: [[pvBtn(lang, lat, lon)], [h7Btn(lang, lat, lon)]] } });
  }
  if (range === 'photo') return photo15(env, chat, lang, lat, lon, place, D);  // the 15 days as one picture
  if (range) {  // one week (or any days asked for), day by day
    const WX = WKX[lang] || WKX.ru, [a, b] = range, Dw = D.filter(x => x.d >= a && x.d <= b);
    const nm0 = place ? `${FLAG[place[4]] || '📍'} <b>${esc(pname(place, lang))}</b>` : `📍 <b>${lat.toFixed(2)}, ${lon.toFixed(2)}</b>`;
    const head = `${nm0} · ${WX.head.replace('{n}', isoKey(a)).replace('{a}', ddm(a)).replace('{b}', ddm(b))}`;
    if (!Dw.length) return tg(env, 'sendMessage', { chat_id: chat, text: `${head}\n\n${WX.far.replace('{last}', ddm(D[D.length - 1].d))}`, parse_mode: 'HTML', reply_markup: weeksKb(lang) });
    const wetW = Dw.filter(wet), mm = Dw.reduce((s_, x) => s_ + (x.mm || 0), 0), lo = Math.min(...Dw.map(x => x.lo)), hi = Math.max(...Dw.map(x => x.hi));
    const brief = [WX.temp.replace('{lo}', deg(lo)).replace('{hi}', deg(hi)), wetW.length ? WX.wet.replace('{n}', wetW.length).replace('{d}', wetW.map(x => wd(x.d)).join(', ')) + (mm >= 1 ? WX.mm.replace('{mm}', Math.round(mm)) : '') : WX.dry];
    const cut = Dw.length < 1 + (Date.parse(b) - Date.parse(a)) / 864e5 ? `\n<i>${WX.part.replace('{last}', ddm(D[D.length - 1].d))}</i>` : '';
    const txt = [head, '', ...brief.map(x => `▸ ${x}`), '', ...Dw.map(x => day(x, x.d === today ? T[lang].tdy : x.d === tmrw ? T[lang].tmw : WDL[lang][new Date(x.d + 'T12:00:00Z').getUTCDay()])), cut, `<i>${K.note}</i>`].join('\n');
    // the week as a picture too: the place's photo, the week's brief, its days
    const cw_ = { name: place ? noEmo(pname(place, lang)) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`, sub: noEmo(head.replace(/<[^>]+>/g, '').replace(nm0.replace(/<[^>]+>/g, ''), '').replace(/^\s*·\s*/, '')), bh: K.brief, nh: K.next.replace(/.*/, { ru: 'По дням', uz: 'Kunma-kun', en: 'Day by day' }[lang]),
      brief: brief.map(noEmo), note: noEmo(K.note), foot: SIGN1, now: null, two: [],
      cols: { ru: ['Ночь', 'День'], uz: ['Tun', 'Kunduz'], en: ['Night', 'Day'] }[lang] || ['Night', 'Day'],
      list: Dw.map(x => ({ wd: WDL[lang][new Date(x.d + 'T12:00:00Z').getUTCDay()], ic: icKey(x.ic), lo: x.lo, hi: x.hi, lot: deg(x.lo), hit: deg(x.hi), p: x.p, mm: x.mm >= 0.5 ? `${x.mm < 9.5 ? x.mm.toFixed(0) : Math.round(x.mm)} ${L.mm}` : '', snow: !!x.snow })) };
    const cq_ = { city: place ? pname(place, 'en') : `${lat.toFixed(1)}, ${lon.toFixed(1)}`, country: place && NAMES[place[4]] ? NAMES[place[4]].en : '', lat, lon, month: +new Date(Date.now() + off * 3600e3).toISOString().slice(5, 7), code: NW ? NW.weather_code : 2, day: true, t: NW && NW.temperature_2m != null ? NW.temperature_2m : Dw[0].hi };
    if (await sendCard(env, chat, cw_, cq_, `${head}`, weeksKb(lang, a))) return true;
    return tg(env, 'sendMessage', { chat_id: chat, text: txt.slice(0, 4000), parse_mode: 'HTML', reply_markup: weeksKb(lang, a) });
  }
  const isAdmin = String(chat) === (await kv(env, 'admin'));  // update times only for the bot's admin
  const text = [`${nm} · ${L.head}`, ...(isAdmin ? [`<i>${I.built ? K.upd : K.run} ${u} (UTC${off >= 0 ? '+' : ''}${off})</i>`] : []), '', ...(nowT ? [nowT, ''] : []),
    `<b>${K.brief}</b>`, ...sum.map(x => `▸ ${x}`), '',
    day(D[0], D[0].d === today ? T[lang].tdy : wd(D[0].d)), ...(D[1] ? [day(D[1], D[1].d === tmrw ? T[lang].tmw : wd(D[1].d))] : []), '',
    ...(rows.length ? [`<b>${K.next}</b>`, qTbl([pad(K.cDay, cw.d) + pad(K.cT, cw.t) + K.cP, ...rows])] : []),
    `<i>${K.note}</i>`].join('\n');
  let kb = kbOver && kbOver.keyboard ? kbOver : null;
  // the picture: the city behind (its season and weather now), the same forecast on it; the text stays the fallback
  const wi = await whereIs(env, lat, lon, lang).catch(() => null);
  const exact = !place || Math.hypot(place[5] - lat, (place[6] - lon) * Math.cos(lat * Math.PI / 180)) > 0.02;  // a sent location, not a town's own point
  const pn = exact && wi && wi.short ? noEmo(wi.short) : place ? noEmo(pname(place, lang)) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
  const geoT = `${wi && wi.addr ? wi.addr + ' · ' : ''}${lat.toFixed(4)}, ${lon.toFixed(4)}`;
  const cardD = { name: pn, sub: `${L.head} · ${wd(D[0].d)}`, bh: K.brief, nh: K.next, brief: sum.map(noEmo).slice(0, 5), note: noEmo(K.note), foot: SIGN1,
    now: NW && NW.temperature_2m != null ? { t: `${NW.temperature_2m > 0.5 ? '+' : ''}${Math.round(NW.temperature_2m)}°`.replace(/^-0°$/, '0°'), ic: wmoKey(NW.weather_code, NW.is_day),
      txt: ((WMO[lang] || WMO.ru)[NW.weather_code] || '').replace(/^./, c => c.toUpperCase()),
      more: `${(NOWX[lang] || NOWX.ru).feels} ${Math.round(NW.apparent_temperature)}° · ${(NOWX[lang] || NOWX.ru).hum} ${Math.round(NW.relative_humidity_2m)}% · ${(NOWX[lang] || NOWX.ru).wind} ${Math.round(NW.wind_speed_10m)} ${(NOWX[lang] || NOWX.ru).ms}${NW.is_day && NW.uv_index != null ? ` · ${uvText(NW.uv_index, lang)}` : ''}`, nc: nowcast(NW, lang), geo: geoT.length > 78 ? geoT.slice(0, 76) + '…' : geoT } : null,
    two: D.slice(0, 2).map((x, k) => ({ w: `${k ? (x.d === tmrw ? T[lang].tmw : wd(x.d)) : (x.d === today ? T[lang].tdy : wd(x.d))} · ${wd(x.d)}`.replace(/^(.+) · \1$/, '$1'), ic: icKey(x.ic), t: `${deg(x.lo)}…${deg(x.hi)}`,
      pr: noEmo(pr(x)), umb: noEmo(umbr(x)), wear: `${K.wear}: ${noEmo(wearText(lang, x.lo, x.hi, x.p, x.snow, x.w))}` })),
    list: Dn.map(x => ({ wd: wd(x.d), ic: icKey(x.ic), lo: x.lo, hi: x.hi, lot: deg(x.lo), hit: deg(x.hi), p: x.p, mm: mmT(x), snow: !!x.snow })) };
  const cardQ = { city: place ? pname(place, 'en') : `${lat.toFixed(1)}, ${lon.toFixed(1)}`, country: place && NAMES[place[4]] ? NAMES[place[4]].en : '', lat, lon, month: +new Date(Date.now() + off * 3600e3).toISOString().slice(5, 7),
    code: NW ? NW.weather_code : 2, day: NW ? !!NW.is_day : true, t: NW && NW.temperature_2m != null ? NW.temperature_2m : D[0].hi, elev: NW ? NW.elev : 0 };
  const ncT = nowcast(NW, lang), nmC = exact && wi && wi.short ? `${(wi.cc && FLAG[wi.cc]) || (place ? FLAG[place[4]] || '📍' : '📍')} <b>${esc(wi.short)}</b>` : nm,  // the flag is the country of the SPOT (from the map), not of the nearest town in the list (near a border that can be the neighbour's)
    capC = `${nmC} · ${L.head}${nowT ? `\n${nowT.split('\n')[0]}` : ''}${ncT ? `\n🕒 ${ncT}` : ''}\n📍 ${esc(geoT)}`;
  if (!kb) { const uu = await getUser(env, chat); kb = replyKb(env, lang, place && NAMES[place[4]] ? place[4] : (uu && NAMES[uu.region] ? uu.region : 'UZ')); }
  // the place on the interactive map: its district and region outlined (Uzbekistan, Kazakhstan, Kyrgyzstan)
  const NR = chat > 0 ? await notifRowFor(env, chat).catch(() => null) : null;  // under the forecast card: «Notify me» (until they are on), instead of the old «send the 15 days every day»
  const rid_ = ['UZ', 'KZ', 'KG'].find(c => { const A = { UZ: [55.9, 73.2, 37.1, 45.6], KZ: [46.4, 87.4, 40.5, 55.5], KG: [69.2, 80.3, 39.1, 43.3] }[c]; return lon >= A[0] && lon <= A[1] && lat >= A[2] && lat <= A[3]; });
  if (rid_ && chat > 0 && !(kbOver && kbOver.keyboard)) {
    const u = `${base(env)}/live.html?r=${rid_}&l=${lang}&lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}&n=${encodeURIComponent(String(nm).replace(/<[^>]+>/g, '').slice(0, 40))}`;
    // (the menu keyboard under the input field is persistent: it stays while this message carries the map button)
    const mk = { inline_keyboard: [[{ text: (MAPB[lang] || MAPB.ru), web_app: { url: u } }], ...(NR ? [NR] : [])] };
    if (await sendCard(env, chat, cardD, cardQ, capC, mk)) return true;
    return tg(env, 'sendMessage', { chat_id: chat, text: text.slice(0, 4000), parse_mode: 'HTML', reply_markup: mk });
  }
  const mk2 = chat > 0 ? (NR ? { inline_keyboard: [NR] } : undefined) : kb;
  if (await sendCard(env, chat, cardD, cardQ, capC, mk2)) return true;
  if (chat > 0) return tg(env, 'sendMessage', { chat_id: chat, text: text.slice(0, 4000), parse_mode: 'HTML', reply_markup: mk2 });
  return tg(env, 'sendMessage', { chat_id: chat, text: text.slice(0, 4000), parse_mode: 'HTML', ...(kb ? { reply_markup: kb } : {}) });
}
/* ---------- 🏙 the forecast of a place as a picture: its city in the season and weather of today behind (Workers AI), the forecast on it.
   The bot writes an SVG (/card/<id>.svg), wsrv.nl turns it into a JPEG, Telegram fetches that: no drawing on the bot's own (tiny) CPU budget. ---------- */
const BOT_ORIGIN = 'https://osmon-bot.vafoev-otabek97.workers.dev';
const xe = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const noEmo = s => String(s || '').replace(/<[^>]+>/g, '').replace(/[\u{1F000}-\u{1FAFF}\u{2190}-\u{21FF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}]/gu, '').replace(/\s+/g, ' ').trim();
const icKey = e => /⛈/.test(e) ? 'storm' : /🌫/.test(e) ? 'fog' : /❄|🌨/.test(e) ? 'snow' : /💧|🌧|☔|🌦/.test(e) ? 'rain' : /⛅|🌤|🌥/.test(e) ? 'part' : /☁/.test(e) ? 'cloud' : /☀|🌞/.test(e) ? 'sun' : /🌙/.test(e) ? 'moon' : 'part';
const wmoKey = (c, day) => c >= 95 ? 'storm' : c >= 85 || (c >= 71 && c <= 77) ? 'snow' : c >= 51 ? 'rain' : c >= 45 ? 'fog' : c === 3 ? 'cloud' : c === 2 ? 'part' : day ? 'sun' : 'moon';
function svgIcon(k, x, y, r) {
  const sun = (cx, cy, rr) => `<circle cx="${cx}" cy="${cy}" r="${rr}" fill="#ffc93c"/>` + [0, 1, 2, 3, 4, 5, 6, 7].map(i => { const a = i * Math.PI / 4; return `<line x1="${(cx + Math.cos(a) * rr * 1.35).toFixed(1)}" y1="${(cy + Math.sin(a) * rr * 1.35).toFixed(1)}" x2="${(cx + Math.cos(a) * rr * 1.75).toFixed(1)}" y2="${(cy + Math.sin(a) * rr * 1.75).toFixed(1)}" stroke="#ffc93c" stroke-width="${(rr * 0.22).toFixed(1)}" stroke-linecap="round"/>`; }).join('');
  const cloud = (cx, cy, rr, col) => `<g fill="${col}"><circle cx="${cx - rr * 0.55}" cy="${cy + rr * 0.15}" r="${rr * 0.55}"/><circle cx="${cx}" cy="${cy - rr * 0.2}" r="${rr * 0.75}"/><circle cx="${cx + rr * 0.6}" cy="${cy + rr * 0.1}" r="${rr * 0.6}"/><rect x="${cx - rr * 0.55}" y="${cy + rr * 0.1}" width="${rr * 1.15}" height="${rr * 0.6}"/></g>`;
  if (k === 'sun') return sun(x, y, r * 0.6);
  if (k === 'moon') return `<circle cx="${x}" cy="${y}" r="${r * 0.6}" fill="#f4e7b5"/><circle cx="${x + r * 0.28}" cy="${y - r * 0.2}" r="${r * 0.5}" fill="#0c1626"/>`;
  if (k === 'part') return sun(x - r * 0.35, y - r * 0.3, r * 0.42) + cloud(x + r * 0.15, y + r * 0.15, r * 0.62, '#eef2f7');
  if (k === 'fog') return [0, 1, 2].map(j => `<line x1="${x - r * 0.75}" y1="${y - r * 0.4 + j * r * 0.4}" x2="${x + r * 0.75}" y2="${y - r * 0.4 + j * r * 0.4}" stroke="#d6dde6" stroke-width="${r * 0.16}" stroke-linecap="round"/>`).join('');
  let s = cloud(x, y - r * 0.15, r * 0.7, k === 'cloud' ? '#e3e9f0' : '#cfd8e3');
  if (k === 'rain') s += [-1, 0, 1].map(i => `<line x1="${x + i * r * 0.38}" y1="${y + r * 0.45}" x2="${x + i * r * 0.38 - r * 0.12}" y2="${y + r * 0.8}" stroke="#5fb0ff" stroke-width="${r * 0.14}" stroke-linecap="round"/>`).join('');
  if (k === 'snow') s += [-1, 0, 1].map(i => `<circle cx="${x + i * r * 0.38}" cy="${y + r * 0.62}" r="${r * 0.11}" fill="#ffffff"/>`).join('');
  if (k === 'storm') s += `<path d="M${x + r * 0.05} ${y + r * 0.3} L${x - r * 0.25} ${y + r * 0.75} L${x + r * 0.02} ${y + r * 0.7} L${x - r * 0.12} ${y + r * 1.05} L${x + r * 0.32} ${y + r * 0.55} L${x + r * 0.05} ${y + r * 0.58} Z" fill="#ffd23c"/>`;
  return s;
}
function wrapT(s, maxw, size, bold, maxl) {  // the lines of a text in a width (DejaVu Sans: ~0.55 em a letter, bold ~0.6)
  const cw = size * (bold ? 0.62 : 0.56), out = []; let line = '';
  for (const w of String(s).split(' ')) { const t = line ? line + ' ' + w : w; if ([...t].length * cw > maxw && line) { out.push(line); line = w; } else line = t; }
  if (line) out.push(line);
  if (out.length > maxl) { out.length = maxl; out[maxl - 1] = out[maxl - 1].replace(/\s*\S*$/, '') + '…'; }
  return out;
}
const tColor = t => { const S = [[-25, [110, 64, 190]], [-10, [70, 110, 220]], [0, [90, 180, 235]], [8, [110, 200, 140]], [16, [235, 210, 70]], [25, [245, 140, 50]], [35, [220, 60, 45]]];
  if (t <= S[0][0]) return `rgb(${S[0][1]})`; const i = S.findIndex(q => t <= q[0]); if (i < 0) return `rgb(${S[S.length - 1][1]})`;
  const a = (t - S[i - 1][0]) / (S[i][0] - S[i - 1][0]); return `rgb(${[0, 1, 2].map(k => Math.round(S[i - 1][1][k] + (S[i][1][k] - S[i - 1][1][k]) * a))})`; };
function fxSvg(fx, W) {  // the season and the weather on the real photo: a colour grade, falling snow or rain
  let s = fx.tint ? `<rect width="${W}" height="1080" fill="${fx.tint}" fill-opacity="${fx.op || 0.18}"/>` : '';
  let r = 12345; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;
  if (fx.snow) for (let i = 0; i < 260; i++) { const x = rnd() * W, y = rnd() * 1000, rr = 1.5 + rnd() * 4; s += `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${rr.toFixed(1)}" fill="#ffffff" fill-opacity="${(0.45 + rnd() * 0.5).toFixed(2)}"/>`; }
  if (fx.rain) for (let i = 0; i < 220; i++) { const x = rnd() * W, y = rnd() * 1000, l = 18 + rnd() * 26; s += `<line x1="${x.toFixed(0)}" y1="${y.toFixed(0)}" x2="${(x - l * 0.25).toFixed(0)}" y2="${(y + l).toFixed(0)}" stroke="#dfeaf5" stroke-opacity="${(0.25 + rnd() * 0.35).toFixed(2)}" stroke-width="1.6"/>`; }
  if (fx.night) s += `<rect width="${W}" height="1080" fill="#0a1430" fill-opacity="0.38"/>`;
  if (fx.fog) s += `<defs><linearGradient id="fg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9edf1" stop-opacity="0.35"/><stop offset="0.55" stop-color="#e9edf1" stop-opacity="0.78"/><stop offset="1" stop-color="#e9edf1" stop-opacity="0.55"/></linearGradient></defs><rect width="${W}" height="1080" fill="url(#fg)"/>`
    + [0, 1, 2, 3, 4].map(i => `<ellipse cx="${(200 + i * 230) % W}" cy="${560 + (i % 3) * 90}" rx="420" ry="70" fill="#ffffff" fill-opacity="0.22"/>`).join('');
  return s;
}
function cardSvg(d, bg) {
  const W = 1080, F = 'font-family="DejaVu Sans, Verdana, sans-serif"', T = (s, x, y, sz, col, o = {}) => `<text x="${x}" y="${y}" ${F} font-size="${sz}" font-weight="${o.b ? 700 : 400}" fill="${col}"${o.a ? ` text-anchor="${o.a}"` : ''}${o.op ? ` fill-opacity="${o.op}"` : ''}${o.sh ? ' filter="url(#sh)"' : ''}>${xe(s)}</text>`;
  const br = d.brief.map(b => wrapT(b, W - 160, 31, false, 2)), nb = br.reduce((s, l) => s + l.length, 0);
  let y = 560, body = '', pbot = 0;
  body += T(d.bh, 56, y, 34, '#ffd29c', { b: 1 }); y += 18;
  {  // a glass panel; every line has a coloured chip by its subject (rain, snow, frost, temperature, wind); lines a little closer than before, the blocks below stay where they were
    const y0 = y, endOld = y + br.reduce((a, L) => a + 46 * L.length, 0), kind = t => /qor|снег|snow/i.test(t) ? '#c9b8ff' : /sovuq|заморозк|мороз|frost|cold/i.test(t) ? '#7fe0ff' : /yog|дожд|осад|rain|zont|umbrella|зонт/i.test(t) ? '#5fb0ff' : /shamol|ветер|wind/i.test(t) ? '#7ee0a8' : '#ffb347';
    const nl = br.reduce((a, L) => a + L.length, 0), hh = 18 + br.length * 14 + nl * 36 + 10;
    pbot = y0 - 6 + hh;
    body += `<rect x="40" y="${y0 - 6}" width="${W - 80}" height="${hh}" rx="26" fill="#06142e" fill-opacity="0.55" stroke="#ffffff" stroke-opacity="0.16" stroke-width="2"/>`;
    let yy = y0 + 14;
    for (const L of br) { const col = kind(L.join(' ')); body += `<rect x="62" y="${yy + 8}" width="16" height="16" rx="5" fill="${col}"/>`; L.forEach((l, i) => { body += T(l, 96, yy + 31 + i * 36, 30, '#ffffff'); }); yy += 36 * L.length + 14; }
    y = endOld;
  }
  y += 26;
  const cw = (W - 112 - 24) / 2;
  if (!d.two.length) y = pbot + 62 - 282;  // (the 282 comes back below) no today/tomorrow block (a week): the days follow the brief panel, below it
  d.two.forEach((o, k) => { const x = 56 + k * (cw + 24);
    body += `<rect x="${x}" y="${y}" width="${cw}" height="236" rx="22" fill="#ffffff" fill-opacity="0.08" stroke="#ffffff" stroke-opacity="0.14" stroke-width="2"/>`;
    body += T(o.w, x + 26, y + 50, 29, '#ffd29c', { b: 1 }) + svgIcon(o.ic, x + cw - 56, y + 46, 40) + T(o.t, x + 26, y + 104, 44, '#ffffff', { b: 1 }) + T(wrapT(o.pr, cw - 52, 26, false, 1)[0], x + 26, y + 144, 26, '#ffffff', { op: 0.85 });
    body += T(wrapT(o.umb, cw - 52, 23, false, 1)[0], x + 26, y + 182, 23, '#ffffff', { op: 0.75 }) + T(wrapT(o.wear, cw - 52, 23, false, 1)[0], x + 26, y + 214, 23, '#ffffff', { op: 0.75 }); });
  y += 236 + 46;
  body += T(d.nh, 56, y, 34, '#ffd29c', { b: 1 }); y += 22;
  const lo = Math.min(...d.list.map(r => r.lo)), hi = Math.max(...d.list.map(r => r.hi)), sp = Math.max(1, hi - lo), bx0 = 470, bw = 250;
  if (d.cols) { body += T(d.cols[1], bx0 - 16, y + 14, 22, '#ffd29c', { a: 'end', b: 1 }) + T(d.cols[0], bx0 + bw + 16, y + 14, 22, '#ffd29c', { b: 1 }); y += 30; }
  d.list.forEach((r, j) => { const yy = y + 16 + j * 58;
    if (j % 2 === 0) body += `<rect x="40" y="${yy}" width="${W - 80}" height="56" rx="14" fill="#ffffff" fill-opacity="0.05"/>`;
    body += T(r.wd, 64, yy + 38, 28, '#ffffff', { b: 1 }) + svgIcon(r.ic, 300, yy + 28, 23) + T(r.hit, bx0 - 16, yy + 38, 27, '#ffffff', { a: 'end', b: 1 });
    let a0 = bx0 + bw * (hi - r.hi) / sp, a1 = bx0 + bw * (hi - r.lo) / sp; if (a1 - a0 < 12) a1 = a0 + 12;
    body += `<defs><linearGradient id="t${j}" x1="0" x2="1"><stop offset="0" stop-color="${tColor(r.hi)}"/><stop offset="1" stop-color="${tColor(r.lo)}"/></linearGradient></defs>`;
    body += `<rect x="${bx0}" y="${yy + 23}" width="${bw}" height="10" rx="5" fill="#ffffff" fill-opacity="0.12"/><rect x="${a0.toFixed(1)}" y="${yy + 23}" width="${(a1 - a0).toFixed(1)}" height="10" rx="5" fill="url(#t${j})"/>`;
    body += T(r.lot, bx0 + bw + 16, yy + 38, 27, '#ffffff', { op: 0.75 });
    if (r.p >= 20) { const col = r.snow ? '#c9a7ff' : '#5fb0ff';
      body += `<path d="M${W - 258} ${yy + 30} L${W - 250} ${yy + 14} L${W - 242} ${yy + 30} A8 8 0 1 1 ${W - 258} ${yy + 30} Z" fill="${col}"/>` + T(`${r.p}%`, W - 230, yy + 38, 27, col, { b: 1 }) + (r.mm ? T(r.mm, W - 60, yy + 38, 25, '#ffffff', { a: 'end', op: 0.7 }) : '');
    } else body += T('—', W - 230, yy + 38, 27, '#ffffff', { op: 0.35 }); });
  y += 16 + d.list.length * 58 + 50;
  body += wrapT(d.note, W - 112, 22, false, 2).map((l, i) => T(l, W / 2, y + i * 30, 22, '#ffffff', { a: 'middle', op: 0.5 })).join(''); y += 64;
  {  // the channel and the bot as two pills, each with its own mark (a ring logo / a paper plane)
    const pill = (x, w, col, handle, icon) => `<rect x="${x}" y="${y - 34}" width="${w}" height="54" rx="27" fill="#ffffff" fill-opacity="0.09" stroke="${col}" stroke-opacity="0.75" stroke-width="2"/>${icon}${T(handle, x + 66, y + 3, 25, '#ffffff', { b: 1 })}`;
    const plane = (cx, cy) => `<path d="M${cx - 13} ${cy} L${cx + 13} ${cy - 11} L${cx + 6} ${cy + 12} L${cx + 1} ${cy + 3} Z" fill="#8fc7ff"/><path d="M${cx - 13} ${cy} L${cx + 1} ${cy + 3} L${cx + 13} ${cy - 11}" fill="none" stroke="#0c1626" stroke-width="1.6"/>`;
    body += pill(86, 400, '#ffb347', '@osmon_obhavo', osmonMark(104, y - 24, 34, '#ffffff', 0.95)) + pill(506, 488, '#7fb8ff', '@ObHavo_ECMWF_bot', plane(124 + 420, y - 7));
    y += 20;
  }
  const H = y + 40;
  const head = T(d.name, 56, 112, d.name.length > 16 ? 52 : 66, '#ffffff', { b: 1, sh: 1 }) + T(d.sub, 58, 162, 30, '#ffffff', { op: 0.9, sh: 1 }) +
    (d.now ? T(d.now.t, W - 56, 140, 120, '#ffffff', { b: 1, a: 'end', sh: 1 }) + svgIcon(d.now.ic, W - 56 - [...d.now.t].length * 72 - 60, 98, 52) + T(d.now.txt, W - 56, 196, 30, '#ffffff', { b: 1, a: 'end', sh: 1 }) + T(d.now.more, W - 56, 238, 24, '#ffffff', { a: 'end', op: 0.9, sh: 1 }) + (d.now.nc ? T(d.now.nc, W - 56, 280, 25, '#ffd29c', { a: 'end', b: 1, sh: 1 }) : '') + (d.now.geo ? T(d.now.geo, W - 56, 318, 20, '#ffffff', { a: 'end', op: 0.85, sh: 1 }) : '') : '');
  return `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
<defs><filter id="sh" x="-5%" y="-20%" width="110%" height="140%"><feDropShadow dx="0" dy="2" stdDeviation="5" flood-color="#000" flood-opacity="0.6"/></filter>
<linearGradient id="gt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#08101e" stop-opacity="0.65"/><stop offset="1" stop-color="#08101e" stop-opacity="0"/></linearGradient>
<linearGradient id="gb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0c1626" stop-opacity="0"/><stop offset="0.55" stop-color="#0c1626" stop-opacity="0.82"/><stop offset="1" stop-color="#0c1626"/></linearGradient></defs>
<rect width="${W}" height="${H}" fill="#0c1626"/>
${bg ? `<image x="0" y="0" width="${W}" height="1080" preserveAspectRatio="xMidYMid slice" href="data:image/jpeg;base64,${bg}" xlink:href="data:image/jpeg;base64,${bg}"/>` : `<rect width="${W}" height="1080" fill="#26476b"/>`}
${fxSvg(d.fx || {}, W)}
<rect width="${W}" height="320" fill="url(#gt)"/><rect y="420" width="${W}" height="480" fill="url(#gb)"/><rect y="899" width="${W}" height="${H - 899}" fill="#0c1626"/>
${head}${body}</svg>`;
}
const b64 = buf => { const u = new Uint8Array(buf); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); };
// fixed photos (Wikimedia Commons / Wikipedia files, straight from the file, no search): Tashkent — the TV tower, the towns of Tashkent
// region — Lake Charvak, any place high in the mountains — the mountains (snowy Chimgan in winter)
const WM = 'https://thumb.wikimedia.org/wikipedia';
const PH = { tower: `${WM}/en/thumb/5/5c/Toshkent_teleminorasi.jpg/1920px-Toshkent_teleminorasi.jpg`, charvak: `${WM}/commons/thumb/2/2b/Panorama_of_Chorvoq.jpg/1920px-Panorama_of_Chorvoq.jpg`,
  chimgan: `${WM}/commons/thumb/6/6e/Chimgan_ski.JPG/1920px-Chimgan_ski.JPG`, river: `${WM}/commons/thumb/6/68/Chirchik_River_in_Khodzhikent.jpg/1920px-Chirchik_River_in_Khodzhikent.jpg` };
const inTashReg = q => q.country === 'Uzbekistan' && q.lat >= 40.55 && q.lat <= 42.3 && q.lon >= 69.0 && q.lon <= 71.3 && Math.hypot(q.lat - 41.31, (q.lon - 69.28) * 0.75) > 0.13;
function fixedPhoto(q) {
  const winter = [12, 1, 2].includes(q.month);
  if ((q.elev || 0) >= 1300) return winter ? PH.chimgan : PH.river;  // the mountains
  if (String(q.city).toLowerCase() === 'tashkent' || (q.country === 'Uzbekistan' && q.lon != null && Math.hypot(q.lat - 41.31, (q.lon - 69.28) * 0.75) <= 0.13)) return PH.tower;
  if (q.lon != null && inTashReg(q)) return (q.elev || 0) >= 800 && winter ? PH.chimgan : PH.charvak;
  return '';
}
async function realPhoto(env, q) {  // a real photo of the place (Wikipedia's picture of its article), cut to a square by wsrv.nl; '' when there is none
  const fx = fixedPhoto(q), ov = '';
  if (fx) {
    const k = `fix:${fx.split('/').pop()}`, row = await env.DB.prepare('SELECT b, t FROM bgimg WHERE k = ?1').bind(k).first();
    if (row && row.b) return row.b;
    const r = await fetch(`https://wsrv.nl/?url=${encodeURIComponent(fx)}&w=1080&h=1080&fit=cover&a=attention&output=jpg&q=78`).catch(() => null);
    if (r && r.ok) { const b = b64(await r.arrayBuffer()); await env.DB.prepare('INSERT OR REPLACE INTO bgimg (k, b, t) VALUES (?1, ?2, ?3)').bind(k, b, Date.now()).run(); return b; }
  }
  if (/^(Russia|Belarus|Moldova|Armenia|Georgia|Ukraine)$/i.test(q.country || '')) return '';  // their Wikipedia pictures are mostly churches: a made picture (no religious buildings) instead
  const key = `real2:${(q.city + '-' + q.country).toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const row = await env.DB.prepare('SELECT b, t FROM bgimg WHERE k = ?1').bind(key).first();
  if (row && (row.b || Date.now() - (row.t || 0) < 3600e3)) return row.b;  // none found: try again after an hour
  let b = '';
  try {
    const UA = { 'user-agent': 'OsmonWeatherBot/1.0 (https://t.me/ObHavo_ECMWF_bot)' };
    const W_ = 'https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=thumbnail|name&pithumbsize=1600';
    for (const u of [...(ov ? [`${W_}&redirects=1&titles=${encodeURIComponent(ov)}`] : []), `${W_}&redirects=1&titles=${encodeURIComponent(q.city)}`, `${W_}&generator=search&gsrlimit=5&gsrsearch=${encodeURIComponent(`${q.city} ${q.country} city`)}`]) {  // the town's own article first
      const j = await fetch(u, { headers: UA }).then(r => r.ok ? r.json() : null).catch(() => null);
      const pages = j && j.query && j.query.pages ? Object.values(j.query.pages).sort((a, c) => (a.index || 0) - (c.index || 0)) : [];
      const p = ov && u.includes(encodeURIComponent(ov)) ? pages.find(x => x.thumbnail) : pages.find(x => x.thumbnail && /\.jpe?g$/i.test(x.pageimage || '') && !/flag|coat|map|locator|emblem|seal|logo|location|airways|boeing|airbus|bombard|russian_|aircraft|church|cathedral|chapel|sobor|monaster|abbey|basilica|kirche|iglesia|eglise|cerkov|cerkev|orthodox|kremlin|cross/i.test(x.pageimage || '')
        && !/airport|airways|battle|invasion|front|ghost|district|region|province|fc$|pfk|club|university|church|cathedral|monaster/i.test(x.title || ''));
      if (!p) continue;
      const r = await fetch(`https://wsrv.nl/?url=${encodeURIComponent(p.thumbnail.source)}&w=1080&h=1080&fit=cover&a=attention&output=jpg&q=78`);
      if (r.ok) { b = b64(await r.arrayBuffer()); break; }
    }
  } catch (e) { console.log('photo', e && e.message); }
  await env.DB.prepare('INSERT OR REPLACE INTO bgimg (k, b, t) VALUES (?1, ?2, ?3)').bind(key, b, Date.now()).run();
  return b;
}
async function cardBg(env, q) {  // the place's real photo with the season and weather laid on it; when there is none, a picture made by Workers AI
  if (!env.DB) return null;
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS bgimg (k TEXT PRIMARY KEY, b TEXT, t INTEGER)').run();
  {
    const north = q.lat >= 0, idx0 = Math.floor((((north ? q.month : (q.month + 5) % 12 + 1)) % 12) / 3), wx0 = wmoKey(q.code, 1);
    q.fx = { fog: wx0 === 'fog', tint: ['#9fc4ff', '#bff0b0', '#ffe2a0', '#ff9a3c'][idx0], op: [0.2, 0.08, 0.06, 0.14][idx0], snow: wx0 === 'snow' || (idx0 === 0 && q.t <= -2 && wx0 !== 'sun'), rain: wx0 === 'rain' || wx0 === 'storm', night: !q.day };
    const real = await realPhoto(env, q);
    if (real) return real;
    q.fx = { night: false };
  }
  const north = q.lat >= 0, m = q.month, idx = Math.floor(((north ? m : (m + 5) % 12 + 1) % 12) / 3);  // 0 winter, 1 spring, 2 summer, 3 autumn
  let season = Math.abs(q.lat) < 23 ? 'tropical' : ['winter', 'spring', 'summer', 'autumn'][idx];
  const SE = { winter: q.t <= 2 ? 'winter, snow on roofs, streets and trees' : 'mild winter, bare trees, no snow', spring: 'spring, fresh green trees and blossoms', summer: 'summer, lush green trees',
    autumn: q.t <= 1 ? 'late autumn, frosty air, a light dusting of first snow, last yellow leaves' : 'autumn, golden and orange leaves', tropical: 'tropical, palm trees and lush greenery' }[season];
  if (season === 'autumn' && q.t <= 1) season = 'lateaut';
  const wx = wmoKey(q.code, 1), WXT = { sun: 'clear blue sky, soft sunlight', part: 'partly cloudy sky', cloud: 'overcast grey sky', rain: 'rain, wet reflective streets', snow: 'falling snow', fog: 'misty fog', storm: 'dramatic storm clouds' }[wx];
  const key = `${(q.city + '-' + q.country).toLowerCase().replace(/[^a-z0-9]+/g, '-')}_${season}_${wx}_${q.day ? 'd' : 'n'}`;
  const row = await env.DB.prepare('SELECT b FROM bgimg WHERE k = ?1').bind(key).first();
  if (row && row.b) return row.b;
  if (!env.AI) return null;
  const prompt = `Beautiful photorealistic view of ${q.city}, ${q.country}: its famous landmarks and characteristic architecture, ${SE}, ${WXT}, ${q.day ? 'daytime' : 'at night, warm city lights glowing'}. Professional travel photography, wide angle, natural colours, sharp details. Do not show any church, cathedral, chapel, cross, onion dome or other religious building. No text, no watermark, no logo.`;
  const r = await env.AI.run('@cf/black-forest-labs/flux-1-schnell', { prompt, steps: 6 }).catch(e => { console.log('bg ai', e && e.message); return null; });
  const b = r && r.image; if (!b) return null;
  await env.DB.prepare('INSERT OR REPLACE INTO bgimg (k, b, t) VALUES (?1, ?2, ?3)').bind(key, b, Date.now()).run();
  return b;
}
async function sendCard(env, chat, d, q, caption, markup) {  // → the Telegram result, or null when the picture could not be made
  try {
    const bg = await cardBg(env, q);
    await env.DB.prepare('CREATE TABLE IF NOT EXISTS cards (id TEXT PRIMARY KEY, s TEXT, t INTEGER)').run();
    const id = [...crypto.getRandomValues(new Uint8Array(9))].map(v => v.toString(16).padStart(2, '0')).join('');
    await env.DB.prepare('DELETE FROM cards WHERE t < ?1').bind(Date.now() - 6 * 3600e3).run();
    await env.DB.prepare('INSERT INTO cards (id, s, t) VALUES (?1, ?2, ?3)').bind(id, cardSvg({ ...d, fx: q.fx }, bg), Date.now()).run();
    const url = `https://wsrv.nl/?url=${encodeURIComponent(`${BOT_ORIGIN}/card/${id}.svg`)}&output=jpg&q=88`;
    const r = await tg(env, 'sendPhoto', { chat_id: chat, photo: url, caption: caption.slice(0, 1024), parse_mode: 'HTML', ...(markup ? { reply_markup: markup } : {}) });
    if (!r.ok) console.log('card', r.description);
    return r.ok ? r : null;
  } catch (e) { console.log('card', e && e.stack); return null; }
}
/* ---------- 🖼 the 15 days of a place as one picture (Full HD, drawn by QuickChart from the same numbers as the text) ---------- */
const PHX = { ru: { btn: '🖼 Фото прогноза на 15 дней', t: '{n} · прогноз на 15 дней', p: 'Вероятность осадков, %', hi: 'Днём, °C', lo: 'Ночью, °C', src: 'Osmon · модели ECMWF (IFS, AIFS) · Bot - @ObHavo_ECMWF_bot · Kanal - @osmon_obhavo', fail: '😔 Не удалось нарисовать картинку, попробуйте позже.' },
  uz: { btn: '🖼 15 kunlik prognoz rasmi', t: '{n} · 15 kunlik prognoz', p: 'Yog‘in ehtimoli, %', hi: 'Kunduzi, °C', lo: 'Kechasi, °C', src: 'Osmon · ECMWF (IFS, AIFS) modellari · Bot - @ObHavo_ECMWF_bot · Kanal - @osmon_obhavo', fail: '😔 Rasmni chizib bo‘lmadi, keyinroq urinib ko‘ring.' },
  en: { btn: '🖼 15-day forecast picture', t: '{n} · 15-day forecast', p: 'Chance of precipitation, %', hi: 'By day, °C', lo: 'At night, °C', src: 'Osmon · ECMWF (IFS, AIFS) models · Bot - @ObHavo_ECMWF_bot · Kanal - @osmon_obhavo', fail: '😔 Could not draw the picture, try again later.' } };
const phBtn = (lang, lat, lon) => ({ text: (PHX[lang] || PHX.ru).btn, callback_data: `PH:${lang}:${(+lat).toFixed(3)}:${(+lon).toFixed(3)}` });
function chart15Svg(X, nm, sub, D, lang, cl) {  // the 15 days as a dark Full HD chart: the day/night temperature band, the chance of rain or snow, the day's icon
  const W = 1920, H = 1080, F = 'font-family="DejaVu Sans, Verdana, sans-serif"', n = D.length;
  const T = (t, x, y, sz, col, o = {}) => `<text x="${x}" y="${y}" ${F} font-size="${sz}" font-weight="${o.b ? 700 : 400}" fill="${col}"${o.a ? ` text-anchor="${o.a}"` : ''}${o.op ? ` fill-opacity="${o.op}"` : ''}>${esc(String(t))}</text>`;
  const x0 = 120, x1 = W - 80, cw = (x1 - x0) / n, cx = i => x0 + cw * (i + 0.5);
  const tmin = Math.min(...D.map(d => d.lo)), tmax = Math.max(...D.map(d => d.hi)), ty0 = 250, ty1 = 600, tsp = Math.max(6, tmax - tmin);
  const ty = t => ty1 - (t - tmin) / tsp * (ty1 - ty0);
  const spline = P => P.map((p, k) => { if (!k) return `M${p[0].toFixed(1)} ${p[1].toFixed(1)}`; const a = P[k - 2] || P[k - 1], b = P[k - 1], c = p, d = P[k + 1] || p;
    return `C${(b[0] + (c[0] - a[0]) / 6).toFixed(1)} ${(b[1] + (c[1] - a[1]) / 6).toFixed(1)} ${(c[0] - (d[0] - b[0]) / 6).toFixed(1)} ${(c[1] - (d[1] - b[1]) / 6).toFixed(1)} ${c[0].toFixed(1)} ${c[1].toFixed(1)}`; }).join(' ');
  const HI = D.map((d, i) => [cx(i), ty(d.hi)]), LO = D.map((d, i) => [cx(i), ty(d.lo)]);
  const band = spline(HI) + ' L' + spline(LO.slice().reverse()).slice(1);
  let o = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs>
<linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#eaf3ff"/><stop offset="0.6" stop-color="#f6f9fd"/><stop offset="1" stop-color="#ffffff"/></linearGradient>
<radialGradient id="glow" cx="0.82" cy="0.05" r="0.6"><stop offset="0" stop-color="#ffb347" stop-opacity="0.30"/><stop offset="1" stop-color="#f08a24" stop-opacity="0"/></radialGradient>
<linearGradient id="band" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff8a3d" stop-opacity="0.22"/><stop offset="1" stop-color="#4f8fff" stop-opacity="0.16"/></linearGradient>
<linearGradient id="rain" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5fb8ff"/><stop offset="1" stop-color="#1f5fc4"/></linearGradient>
<linearGradient id="snow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e2d2ff"/><stop offset="1" stop-color="#8b5fe0"/></linearGradient>
<filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6"/></filter></defs>
<rect width="${W}" height="${H}" fill="url(#bg)"/><rect width="${W}" height="${H}" fill="url(#glow)"/>`;
  // the title
  o += `<rect x="56" y="58" width="10" height="92" rx="5" fill="#f08a24"/>` + T(nm, 90, 112, 56, '#13233c', { b: 1 }) + T(sub, 92, 152, 28, '#c4610f') + (cl ? T(cl, 92, 186, 21, '#7a8aa0') : '');
  const lg = [['#ff8a3d', X.hi], ['#6aa8ff', X.lo], ['#3d8fe6', X.p]]; let lx = W - 80;
  for (const [c, t] of lg.slice().reverse()) { const w = [...t].length * 14 + 54; lx -= w; o += `<rect x="${lx}" y="86" width="${w - 14}" height="44" rx="22" fill="#ffffff" stroke="#d5e2f1" stroke-width="2"/><circle cx="${lx + 22}" cy="108" r="8" fill="${c}"/>` + T(t, lx + 38, 117, 24, '#33445c'); }
  // the columns: today, the weekends
  D.forEach((d, i) => { const wd = new Date(d.d + 'T12:00:00Z').getUTCDay();
    if (i === 0) o += `<rect x="${(x0 + cw * i + 4).toFixed(1)}" y="196" width="${(cw - 8).toFixed(1)}" height="${H - 250}" rx="18" fill="#ffb347" fill-opacity="0.16" stroke="#f08a24" stroke-opacity="0.45" stroke-width="2"/>`;
    else if (wd === 0 || wd === 6) o += `<rect x="${(x0 + cw * i + 4).toFixed(1)}" y="196" width="${(cw - 8).toFixed(1)}" height="${H - 250}" rx="18" fill="#2b5c9e" fill-opacity="0.05"/>`; });
  // the temperature scale
  for (let t = Math.ceil(tmin / 5) * 5; t <= tmax; t += 5) { const y = ty(t).toFixed(1); o += `<line x1="${x0}" y1="${y}" x2="${x1}" y2="${y}" stroke="#1d3150" stroke-opacity="${t === 0 ? 0.35 : 0.08}" stroke-width="${t === 0 ? 2 : 1}"${t === 0 ? ' stroke-dasharray="8 8"' : ''}/>` + T(`${t > 0 ? '+' : ''}${t}°`, x0 - 18, +y + 8, 22, '#5d6f88', { a: 'end' }); }
  o += `<path d="${band} Z" fill="url(#band)"/>`;
  o += `<path d="${spline(HI)}" fill="none" stroke="#ff8a3d" stroke-width="10" stroke-opacity="0.25" filter="url(#sh)"/><path d="${spline(HI)}" fill="none" stroke="#ff8a3d" stroke-width="5" stroke-linecap="round"/>`;
  o += `<path d="${spline(LO)}" fill="none" stroke="#3f86f0" stroke-width="10" stroke-opacity="0.22" filter="url(#sh)"/><path d="${spline(LO)}" fill="none" stroke="#3f86f0" stroke-width="4" stroke-linecap="round"/>`;
  const sg = v => { const r = Math.round(v); return `${r > 0 ? '+' : ''}${r}°`; };
  D.forEach((d, i) => { const [x, yh] = HI[i], yl = LO[i][1];
    o += `<circle cx="${x.toFixed(1)}" cy="${yh.toFixed(1)}" r="8" fill="#ffffff" stroke="#ff7a24" stroke-width="4"/><circle cx="${x.toFixed(1)}" cy="${yl.toFixed(1)}" r="7" fill="#ffffff" stroke="#3f86f0" stroke-width="3.5"/>`;
    o += T(sg(d.hi), x, yh - 20, 27, '#c2410c', { a: 'middle', b: 1 }) + T(sg(d.lo), x, yl + 38, 23, '#1d5fc9', { a: 'middle', b: 1 }); });
  // the chance of precipitation
  const py1 = 860, ph = 180;
  o += `<line x1="${x0}" y1="${py1}" x2="${x1}" y2="${py1}" stroke="#1d3150" stroke-opacity="0.15"/>`;
  D.forEach((d, i) => { const x = cx(i), bw = cw * 0.56, h = Math.max(6, ph * d.p / 100), col = d.p < 15 ? '#ffffff' : null;
    o += col ? `<rect x="${(x - bw / 2).toFixed(1)}" y="${py1 - 6}" width="${bw.toFixed(1)}" height="6" rx="3" fill="#1d3150" fill-opacity="0.12"/>`
      : `<rect x="${(x - bw / 2).toFixed(1)}" y="${(py1 - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="10" fill="url(#${d.snow ? 'snow' : 'rain'})" fill-opacity="${(0.55 + d.p / 220).toFixed(2)}"/>`;
    const mmt = d.mm >= 0.5 ? `${d.mm < 9.5 ? d.mm.toFixed(0) : Math.round(d.mm)} ${lang === 'ru' ? 'мм' : 'mm'}` : '', inb = mmt && h >= 46;
    if (d.p >= 15) o += T(`${Math.round(d.p)}%`, x, py1 - h - 12, 23, d.snow ? '#7a4bc8' : '#1c63c0', { a: 'middle', b: 1 });
    if (mmt) o += inb ? T(mmt, x, py1 - 14, 19, '#ffffff', { a: 'middle', op: 0.9 }) : T(mmt, x, py1 - h - 42, 18, '#4a5d78', { a: 'middle' }); });
  // the days
  D.forEach((d, i) => { const t = new Date(d.d + 'T12:00:00Z'), x = cx(i), we = t.getUTCDay() === 0 || t.getUTCDay() === 6;
    o += `<circle cx="${x.toFixed(1)}" cy="906" r="31" fill="#2f5f96"/>` + svgIcon(icKey(d.ic), x, 902, 22) + T(WD[lang][t.getUTCDay()], x, 966, 25, i === 0 ? '#c4610f' : we ? '#d0453a' : '#13233c', { a: 'middle', b: 1 }) + T(`${String(t.getUTCDate()).padStart(2, '0')}.${String(t.getUTCMonth() + 1).padStart(2, '0')}`, x, 996, 21, '#5d6f88', { a: 'middle' }); });
  o += T(X.src, W / 2, H - 30, 22, '#7a8aa0', { a: 'middle' });
  return o + '</svg>';
}
async function photo15(env, chat, lang, lat, lon, place, D) {
  const X = PHX[lang] || PHX.ru, ll = `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
  const wh = place ? null : await whereIs(env, lat, lon, lang).catch(() => null);  // a point on the map: its name from OpenStreetMap (the coordinates go small under the name)
  const nm = place ? pname(place, lang) : (wh && wh.short) || ll;  // no flag: the picture's font has no flags
  const cn = place && NAMES[place[4]] ? NAMES[place[4]][lang] : wh && wh.full && wh.full !== wh.short ? wh.full.split(', ').slice(1).join(', ') : '', sub = [cn, X.t.replace('{n} · ', '')].filter(Boolean).join(' · ');
  const cl = `${Math.abs(lat).toFixed(2)}°${lat >= 0 ? 'N' : 'S'}, ${Math.abs(lon).toFixed(2)}°${lon >= 0 ? 'E' : 'W'}`;
  try {
    await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
    await env.DB.prepare('CREATE TABLE IF NOT EXISTS cards (id TEXT PRIMARY KEY, s TEXT, t INTEGER)').run();
    const id = [...crypto.getRandomValues(new Uint8Array(9))].map(v => v.toString(16).padStart(2, '0')).join('');
    await env.DB.prepare('INSERT INTO cards (id, s, t) VALUES (?1, ?2, ?3)').bind(id, chart15Svg(X, nm, sub, D, lang, cl), Date.now()).run();
    const url = `https://wsrv.nl/?url=${encodeURIComponent(`${BOT_ORIGIN}/card/${id}.svg`)}&output=jpg&q=90`;
    const cap = `🖼 <b>${esc(X.t.replace('{n}', nm))}</b>\n<i>${esc(X.src)}</i>`, mk = chat > 0 ? { reply_markup: { inline_keyboard: [[pvBtn(lang, lat, lon)], [h7Btn(lang, lat, lon)]] } } : {};
    const o = await tg(env, 'sendPhoto', { chat_id: chat, photo: url, caption: cap, parse_mode: 'HTML', ...mk });
    if (o.ok) return o;
    console.log('photo15', o.description);
  } catch (e) { console.log('photo15', e && e.stack); }
  return tg(env, 'sendMessage', { chat_id: chat, text: X.fail });
}
/* ---------- 🎬 the 15-day video of a place on demand: the country's video and the place's close-up (.github/workflows/place15.yml) ---------- */
const PVX = { ru: { btn: '🎬 Видео 15 дней по часам: страна + это место', wait: '⏳ Готовлю 2 видео: вся страна и {n} крупно — осадки и температура на 15 дней по часам. Пришлю сюда минут через 5–7.', waitP: '⏳ Видео страны — выше. Крупный план «{n}» готовлю, пришлю минут через 5.', late: '😔 Видео не успело подготовиться, попробуйте ещё раз чуть позже.', capC: '🎬 {n}: вероятность осадков и температура на 15 дней по часам', capP: '📍 {n}: вероятность осадков и температура на 15 дней по часам', busy: '⏳ Видео уже готовится, пришлю, как будет готово.', fail: '😔 Не удалось запустить подготовку видео, попробуйте позже.' },
  uz: { btn: '🎬 15 kunlik soatma-soat video: davlat + shu joy', wait: '⏳ 2 ta video tayyorlayapman: butun davlat va {n} yaqindan — 15 kunga soatma-soat yog‘in va harorat. 5–7 daqiqada shu yerga yuboraman.', waitP: '⏳ Davlat videosi — yuqorida. «{n}» yaqindan videosini tayyorlayapman, taxminan 5 daqiqada yuboraman.', late: '😔 Video tayyor bo‘lmadi, birozdan keyin qayta urinib ko‘ring.', capC: '🎬 {n}: 15 kunga soatma-soat yog‘in ehtimoli va harorat', capP: '📍 {n}: 15 kunga soatma-soat yog‘in ehtimoli va harorat', busy: '⏳ Video tayyorlanmoqda, tayyor bo‘lishi bilan yuboraman.', fail: '😔 Videoni tayyorlashni boshlab bo‘lmadi, keyinroq urinib ko‘ring.' },
  en: { btn: '🎬 15-day hourly video: country + this place', wait: '⏳ Preparing 2 videos: the whole country and {n} close up — precipitation and temperature for 15 days by the hour. I will send them here in 5–7 minutes.', waitP: '⏳ The country video is above. The close-up of «{n}» is on its way, in about 5 minutes.', late: '😔 The video was not ready in time, please try again a little later.', capC: '🎬 {n}: chance of precipitation and temperature for 15 days by the hour', capP: '📍 {n}: chance of precipitation and temperature for 15 days by the hour', busy: '⏳ The video is being prepared, I will send it when it is ready.', fail: '😔 Could not start the video, try again later.' } };
const pvBtn = (lang, lat, lon) => ({ text: (PVX[lang] || PVX.ru).btn, callback_data: `PV:${lang}:${(+lat).toFixed(3)}:${(+lon).toFixed(3)}`, style: 'primary' });
/* ---------- 🕒 the 72-hour vertical video of a place on demand (.github/workflows/city72.yml → od-<chat>-h72, sent by pvTick) ---------- */
const H7X = { ru: { btn: '🕒 Видео на 72 часа по часам', dl: '⬇️ Скачать видео', retry: '🔄 Повторить', cap: '🕒 {n}: прогноз на 72 часа по часам · местное время', prog: '⏳ Готовлю видео на 72 часа: {n}', busy: '⏳ Видео уже готовится, дождитесь его — повторный запуск пока недоступен.', fail: '😔 Не удалось подготовить видео. Нажмите «Повторить».' },
  uz: { btn: '🕒 72 soatlik soatma-soat video', dl: '⬇️ Videoni yuklab olish', retry: '🔄 Qayta urinish', cap: '🕒 {n}: 72 soatlik soatma-soat prognoz · mahalliy vaqt', prog: '⏳ 72 soatlik video tayyorlanmoqda: {n}', busy: '⏳ Video tayyorlanmoqda, kuting — qayta ishga tushirish hozircha mumkin emas.', fail: '😔 Videoni tayyorlab bo‘lmadi. «Qayta urinish» tugmasini bosing.' },
  en: { btn: '🕒 72-hour hourly video', dl: '⬇️ Download video', retry: '🔄 Retry', cap: '🕒 {n}: 72-hour forecast, hour by hour · local time', prog: '⏳ Preparing the 72-hour video: {n}', busy: '⏳ The video is already being prepared, please wait — a new run is not available yet.', fail: '😔 Could not prepare the video. Press «Retry».' } };
const h7Cb = (lang, lat, lon) => `H7:${lang}:${(+lat).toFixed(3)}:${(+lon).toFixed(3)}`;
const h7Btn = (lang, lat, lon) => ({ text: (H7X[lang] || H7X.ru).btn, callback_data: h7Cb(lang, lat, lon) });
const h7Bar = pc => { const n = Math.max(0, Math.min(10, Math.round(pc / 10))); return '▰'.repeat(n) + '▱'.repeat(10 - n) + ` ${Math.round(pc)}%`; };
async function cityVideo72(env, chat, lang, lat, lon) {
  const X = H7X[lang] || H7X.ru, L2 = ['uz', 'en'].includes(lang) ? lang : 'ru';
  const pend = JSON.parse((await kv(env, 'pv_pend')) || '[]');
  if (pend.some(x => x.h7 && x.c === String(chat) && Date.now() - x.t < 12 * 60e3)) return tg(env, 'sendMessage', { chat_id: chat, text: X.busy });  // one at a time per person
  const p = await nearestPlace(env, lat, lon, 25), coord = `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
  const wi = await whereIs(env, lat, lon, L2).catch(() => null), name = wi ? wi.short : p ? pname(p, L2) : coord;
  const m = await tg(env, 'sendMessage', { chat_id: chat, text: `${X.prog.replace('{n}', name)}\n${h7Bar(3)}` });
  const r = await ghApi(env, 'actions/workflows/city72.yml/dispatches', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ref: 'main', inputs: { lat: String(lat), lon: String(lon), name, lang: L2, chat: String(chat) } }) });
  if (!r.ok) { console.log('city72', r.status, await r.text()); return tg(env, 'editMessageText', { chat_id: chat, message_id: m.result && m.result.message_id, text: X.fail, reply_markup: { inline_keyboard: [[{ text: X.retry, callback_data: h7Cb(lang, lat, lon) }]] } }); }
  pend.push({ c: String(chat), l: L2, n: name, t: Date.now(), k: ['h72'], h7: 1, lat, lon, mid: m.result && m.result.message_id, pt: 0 }); await setKv(env, 'pv_pend', JSON.stringify(pend));
}
// a place's video already made in the last 12 hours within 10 km (same language) goes out again at once: Telegram keeps the file, nothing is built
async function pvCached(env, lat, lon, L2) {
  await env.DB.exec('CREATE TABLE IF NOT EXISTS pvc (id INTEGER PRIMARY KEY AUTOINCREMENT, lat REAL, lon REAL, lang TEXT, fid TEXT, n TEXT, f TEXT, t INTEGER)');
  const rows = (await env.DB.prepare('SELECT * FROM pvc WHERE lang = ?1 AND t > ?2 AND lat BETWEEN ?3 AND ?4 AND lon BETWEEN ?5 AND ?6')
    .bind(L2, Date.now() - 12 * 3600e3, lat - 0.1, lat + 0.1, lon - 0.13, lon + 0.13).all()).results || [];
  let best = null, bd = 10;
  for (const r of rows) { const d = Math.hypot((r.lat - lat) * 111, (r.lon - lon) * 111 * Math.cos(lat * Math.PI / 180)); if (d <= bd) { bd = d; best = r; } }
  return best;
}
async function placeVideo(env, chat, lang, lat, lon) {
  const X = PVX[lang] || PVX.ru, key = `pv_${chat}`, last = +(await kv(env, key) || 0);
  const L2 = lang === 'uz' ? 'uz' : 'ru';  // since 05.12.2026 no old video is sent: the videos are made fresh, then a 3-2-1 and they go out
  await env.DB.exec('CREATE TABLE IF NOT EXISTS pvq (day TEXT, lat REAL, lon REAL, lang TEXT, n INTEGER, PRIMARY KEY (day, lat, lon, lang))');  // which places people ask for: built ahead every night
  await env.DB.prepare('INSERT INTO pvq (day, lat, lon, lang, n) VALUES (?1, ?2, ?3, ?4, 1) ON CONFLICT (day, lat, lon, lang) DO UPDATE SET n = n + 1')
    .bind(todayTZ(), Math.round(lat * 20) / 20, Math.round(lon * 20) / 20, L2).run().catch(() => {});
  if (Date.now() - last < 4 * 60e3) return tg(env, 'sendMessage', { chat_id: chat, text: X.busy });
  const p = await nearestPlace(env, lat, lon, 25), coord = `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
  const wi = await whereIs(env, lat, lon, lang), name = wi ? wi.short : p ? pname(p, lang) : coord;
  const full = `${wi ? wi.full : name} · ${coord}`, iso = p ? p[4] : (wi && wi.cc) || '';  // under the video: which place it is, with its district and region
  const cn = iso && NAMES[iso] ? NAMES[iso][lang] : '';
  // the country's video is built every run anyway: when it is there, it goes out now and only the close-up is made
  const cv = null;
  const r = await ghApi(env, 'actions/workflows/place15.yml/dispatches', { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { lat: String(lat), lon: String(lon), name, iso, lang: L2, chat: String(chat), only: cv ? 'place' : '' } }) });
  if (!r.ok) { console.log('place15', r.status, await r.text()); return tg(env, 'sendMessage', { chat_id: chat, text: X.fail }); }
  await setKv(env, key, String(Date.now()));
  const pend = JSON.parse((await kv(env, 'pv_pend')) || '[]').filter(x => (x.h7 || x.c !== String(chat)) && Date.now() - x.t < 90 * 60e3);
  const m = await tg(env, 'sendMessage', { chat_id: chat, text: `${X.wait.replace('{n}', name)}\n${h7Bar(3)}` });
  pend.push({ c: String(chat), l: lang, n: name, f: full, cn, t: Date.now(), k: ['country', 'place'], lat, lon, L2, mid: m.ok ? m.result.message_id : undefined }); await setKv(env, 'pv_pend', JSON.stringify(pend));
  return m;
}
// the on-demand videos are made by GitHub (place15.yml → branch od-<chat>); every cron run the bot looks for the finished ones and sends them
// what is new in the bot: sent once to the bot's admin on the next cron run after a deploy
const CHANGES = { v: '2026-12-04', text: `🆕 <b>Что изменилось в Osmon</b> · 4 декабря

🌧 <b>Осадки на 6 часов</b> — анимация карты Узбекистана (дождь / снег) на белом фоне, нежные краски, блок «Ogohlantirish»: это модельный прогноз ECMWF, не радар. Версии uz / ru / en.
🏔 <b>Горы</b> — видео гор Узбекистана и мира в Full HD, дни недели полностью (juma, shanba…) с датами; кнопка «🎞 GIF» отдельно, само видео теперь обычное, не GIF.
🎬 <b>Видео</b> — у всех видео есть аудиодорожка (Telegram больше не помечает их как GIF); печать бота обновлена.
🌡 <b>Шкала температуры</b> в видео 15 дней: −40…+45° с делениями каждые 5°, выделена линия 0°, линия динамики внизу окрашена по этой шкале.
🗺 <b>Подписи координат</b> больше не налезают на легенду (все видео с картой).
🌙 <b>«Сегодня ночью по областям»</b>: ночью луна вместо солнца, каждая область по очереди подсвечивается.

🤖 <b>Бот</b>
• Под видео и фото в канале — кнопки «Viloyatlar / Области / Regions»: открывают бота и сразу присылают карту регионов.
• Страны: кнопки континентов вернулись; в Азии — страны СНГ и тюркские; Европа, Америка, Африка, Океания сразу открывают карты всего континента.
• Области Узбекистана — по зонам: Центр (Ташкент), Долина, Самарканд · Бухара · Навои, Юг, Северо-запад.
• Таблицы погоды — в формате цитаты.
• Карточка 15 дней: «Qisqacha» в стеклянной панели с цветными метками; в фото мест нет церквей.
• English: маршрут, дороги Ташкента, меню новых видео, спутник, брифинг, сравнение с прошлым годом, вопросы боту.

🛠 <b>Исправлено</b>: упавшие сборки (видео 15 дней, место, спутник, snow), видео Ташкента больше не дублируется администратору при каждой пересборке.` };
async function changesTick(env) {
  const admin = await kv(env, 'admin'); if (!admin || (await kv(env, 'changes_v')) === CHANGES.v) return;
  await setKv(env, 'changes_v', CHANGES.v);
  await tg(env, 'sendMessage', { chat_id: admin, text: CHANGES.text, parse_mode: 'HTML' });
}
// the channel @osmon_obhavo: every morning a 15-day video of each of Uzbekistan's 14 provinces (place15.yml, the same close-up as "my place");
// each is tagged <channel>x<k> so the 14 runs do not share one branch, and pvTick sends it to the channel as soon as it is ready
const CHAN = -1005868797289;
// special videos (El Niño, the world's day…): when a build has put the file on its branch, the channel gets it once, then every
// person who uses the bot, a few per run (Workers: 50 requests a run), by Telegram's file id; quietly at night
// one-off (2026-12-03): the three province videos (15 days ×2, 48 hours) → the channel, ONE post each in Uzbek AND Russian, then every province's outlook in both languages
const REG_SHA = 'd6bab9fcff2c6f75d2eb512d155464fef932c644', REG_KEY = 'reg_once_20261203';
const REG_PROV = [['Toshkent shahri', 'г. Ташкент', 41.311, 69.279], ['Toshkent viloyati', 'Ташкентская область', 41.0, 69.36], ['Andijon viloyati', 'Андижанская область', 40.783, 72.344], ['Farg‘ona viloyati', 'Ферганская область', 40.384, 71.784], ['Namangan viloyati', 'Наманганская область', 40.998, 71.673], ['Sirdaryo viloyati', 'Сырдарьинская область', 40.49, 68.785], ['Jizzax viloyati', 'Джизакская область', 40.116, 67.842], ['Samarqand viloyati', 'Самаркандская область', 39.655, 66.976], ['Qashqadaryo viloyati', 'Кашкадарьинская область', 38.861, 65.79], ['Surxondaryo viloyati', 'Сурхандарьинская область', 37.224, 67.278], ['Buxoro viloyati', 'Бухарская область', 39.768, 64.421], ['Navoiy viloyati', 'Навоийская область', 40.103, 65.374], ['Xorazm viloyati', 'Хорезмская область', 41.55, 60.631], ['Qoraqalpog‘iston Respublikasi', 'Республика Каракалпакстан', 42.461, 59.611]];
const REG_VID = [
  ['regions_seg15a_uz.mp4', '15 kunlik ob-havo · 1-qism', 'Toshkent shahri va viloyati, Andijon, Farg‘ona, Namangan, Sirdaryo, Jizzax', 'Прогноз на 15 дней · часть 1', 'г. Ташкент и область, Андижан, Фергана, Наманган, Сырдарья, Джизак'],
  ['regions_seg15b_uz.mp4', '15 kunlik ob-havo · 2-qism', 'Samarqand, Qashqadaryo, Surxondaryo, Buxoro, Navoiy, Xorazm, Qoraqalpog‘iston', 'Прогноз на 15 дней · часть 2', 'Самарканд, Кашкадарья, Сурхандарья, Бухара, Навои, Хорезм, Каракалпакстан'],
  ['regions_seg48_uz.mp4', '48 soatlik ob-havo · 14 viloyat', 'Butun respublika bo‘yicha, har bir viloyatga yaqinlashib', 'Прогноз на 48 часов · 14 областей', 'По всей республике, с приближением к каждой области']];
async function regionsOutlook(env, head) {  // every province's 15 days from ECMWF IFS (the model itself, not a blend), in Uzbek and Russian
  const MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], MR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const q = new URLSearchParams({ latitude: REG_PROV.map(p => p[2]).join(','), longitude: REG_PROV.map(p => p[3]).join(','), daily: 'temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum', models: 'ecmwf_ifs025', forecast_days: '15', timezone: 'Asia/Tashkent' });
  let J = await fetch('https://api.open-meteo.com/v1/forecast?' + q).then(r => r.json()); J = Array.isArray(J) ? J : [J];
  const pick = (d, n) => d[n] || d[n + '_ecmwf_ifs025'];
  const U = [`🗺 <b>14 viloyat · keyingi 15 kun</b>`], R = [`🗺 <b>14 областей · ближайшие 15 дней</b>`], sg = v => (v > 0.5 ? '+' : '') + String(Math.round(v)).replace('-', '−');
  REG_PROV.forEach((p, i) => {
    const d = J[i].daily, pr = pick(d, 'precipitation_sum').map(x => x || 0), sn = pick(d, 'snowfall_sum').map(x => x || 0), k = pr.indexOf(Math.max(...pr)), dt = new Date(d.time[k] + 'T00:00:00Z'), snow = sn[k] >= 0.3;
    const tt = `${sg(Math.min(...pick(d, 'temperature_2m_min')))}…${sg(Math.max(...pick(d, 'temperature_2m_max')))}°`;
    const eu = pr[k] < 1 ? 'sezilarli yog‘in kutilmaydi' : `eng ko‘p ${snow ? 'qor' : 'yog‘in'}: ${dt.getUTCDate()}-${MU[dt.getUTCMonth()]}, ≈${Math.round(pr[k])} mm`;
    const er = pr[k] < 1 ? 'заметных осадков не ожидается' : `больше всего ${snow ? 'снега' : 'осадков'}: ${dt.getUTCDate()} ${MR[dt.getUTCMonth()]}, ≈${Math.round(pr[k])} мм`;
    U.push(`• <b>${p[0]}</b>: ${tt}; ${eu}`); R.push(`• <b>${p[1]}</b>: ${tt}; ${er}`);
  });
  return (head ? head[0] + '\n\n' : '') + U.join('\n') + '\nMa’lumot: ECMWF IFS.\n\n' + (head ? head[1] + '\n\n' : '') + R.join('\n') + '\nДанные: ECMWF IFS.';
}
// one-off (2026-12-03): the weather video as a GIF to the owner only (a try of the new 🎞 button)
// 06.12.2026: the new main menu goes to EVERYONE (the bottom keyboard stays on a phone until it is replaced): 45 people per tick, silent, only the keyboard is replaced — settings, places and subscriptions are not touched
const KBR = { ru: '🔄 Меню обновлено: кнопки теперь под сообщением.', uz: '🔄 Menyu yangilandi: tugmalar endi xabar ostida.', en: '🔄 The menu is updated: the buttons are now under the message.' };
async function kbResetAll(env, n = 10) {
  if (n < 1) return;
  const D_ = 'kb_inline_20261206_done', C_ = 'kb_inline_20261206_cur'; if (await kv(env, D_)) return;
  const cur = +(await kv(env, C_) || 0);
  const rows = (await env.DB.prepare("SELECT chat_id, lang, region FROM users WHERE chat_id > ?1 AND chat_id > 0 AND lang IS NOT NULL AND lang <> '' ORDER BY chat_id LIMIT ?2").bind(cur, n).all()).results || [];
  if (!rows.length) { await setKv(env, D_, String(Date.now())); return; }
  let last = cur;
  for (const u of rows) { try { await kbSend(env, u.chat_id, u.lang, u.region); last = u.chat_id; } catch (e) { console.log('kbReset', u.chat_id, e && e.message); if (/subrequests/i.test(String(e && e.message))) break; last = u.chat_id; } }
  await setKv(env, C_, String(last));
}
async function cleanOnce(env) {  // 07.12.2026 (one-off): the decade-forecast posts that buttons pressed under channel posts sent INTO the channel
  if (await kv(env, 'clean_fd_1207')) return; const out = [];
  for (const id of [550, 551, 552, 553, 565, 566, 567, 568, 569, 570, 571, 572]) { const r = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id }).catch(e => ({ ok: false, description: String(e) })); out.push(`${id}:${r && r.ok ? 'ok' : (r && r.description || '?')}`); }
  await setKv(env, 'clean_fd_1207', out.join(' ').slice(0, 900));
}
async function cmdsOnce(env) {  // 06.12.2026: /start goes to the top of the ☰ menus (the same call as /setup makes, without opening it)
  const k = 'cmds_once_20261206b'; if (await kv(env, k)) return; await setKv(env, k, '1');
  try { await setCommands(env); const a = await kv(env, 'admin'); if (a) await adminMenu(env, a); } catch (e) { console.log('cmdsOnce', e && e.message); }
}
async function gifOnce(env) {
  const k = 'gif_once_20261203'; if (await kv(env, k)) return; await setKv(env, k, '1');
  const admin = +(await kv(env, 'admin') || 0); if (!admin) return;
  try {
    const url = await vidUrl('UZ', 'ru'); if (!url) return tg(env, 'sendMessage', { chat_id: admin, text: 'GIF: видео пока не готово.' });
    const cap = '🎞 <b>Узбекистан · осадки и температура · 15 дней</b>\nТак выглядит GIF: играет сам, по кругу. Кнопка «🎞 Погода · GIF» — в меню видео (откройте его заново командой /v).';
    let r = await tg(env, 'sendAnimation', { chat_id: admin, animation: url + '?v=' + Math.floor(Date.now() / 1800e3), caption: cap, parse_mode: 'HTML', width: 1920, height: 1080 });
    if (!r.ok) {
      const g = await fetch(url); if (!g.ok) throw new Error('fetch ' + g.status);
      const fd = new FormData(); fd.append('chat_id', String(admin)); fd.append('parse_mode', 'HTML'); fd.append('caption', cap); fd.append('animation', await g.blob(), 'weather.mp4');
      r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendAnimation`, { method: 'POST', body: fd })).json();
    }
    if (!r.ok) await tg(env, 'sendMessage', { chat_id: admin, text: 'GIF: не удалось отправить — ' + (r.description || '?') });
  } catch (e) { console.log('gifOnce', e && e.message); }
}

async function regionsFix(env) {  // the first outlook was built from Open-Meteo's own blend; this one is from ECMWF IFS
  const k = 'reg_fix_20261203'; if (await kv(env, k)) return; await setKv(env, k, '1');
  try { const r = await tg(env, 'sendMessage', { chat_id: CHAN, text: await regionsOutlook(env, ['🔄 <i>Yangilandi: prognoz ECMWF IFS modelidan olindi.</i>', '🔄 <i>Обновлено: прогноз взят из модели ECMWF IFS.</i>']), parse_mode: 'HTML', disable_web_page_preview: true }); console.log('regionsFix', r.ok, r.description); } catch (e) { console.log('regionsFix', e && e.message); }
}
async function regionsOnce(env) {
  const st = JSON.parse((await kv(env, REG_KEY)) || '{}'); if (st.done) return;
  await setKv(env, REG_KEY, JSON.stringify({ ...st, done: true, at: Date.now() }));  // first: never twice
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${REG_SHA}/${f}`;
  try {
    for (const [f, tu, su, tr, sr] of REG_VID) {
      const cap = `🎬 <b>${tu}</b>\n${su}.\nPastdagi grafik: ustunlar — yog‘in ehtimoli, chiziq — harorat. Har 3 soatda bitta kadr.\n\n🎬 <b>${tr}</b>\n${sr}.\nГрафик внизу: столбики — вероятность осадков, линия — температура. Один кадр каждые 3 часа.`;
      const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: raw(f), supports_streaming: true, width: 1920, height: 1080, caption: cap, parse_mode: 'HTML' });
      if (!r.ok) {  // a file of ~44 MB is too big for Telegram to fetch by a link: upload it ourselves
        const g = await fetch(raw(f)); if (!g.ok) throw new Error('fetch ' + f);
        const fd = new FormData(); fd.append('chat_id', String(CHAN)); fd.append('supports_streaming', 'true'); fd.append('width', '1920'); fd.append('height', '1080'); fd.append('parse_mode', 'HTML'); fd.append('caption', sig(cap)); fd.append('video', await g.blob(), f);
        const r2 = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json(); if (!r2.ok) throw new Error(r2.description);
      }
    }
    await tg(env, 'sendMessage', { chat_id: CHAN, text: await regionsOutlook(env), parse_mode: 'HTML', disable_web_page_preview: true });
  } catch (e) { console.log('regionsOnce', e && e.message); await setKv(env, REG_KEY, JSON.stringify({ done: true, err: String(e && e.message), at: Date.now() })); }
}

// a channel post: one video, one caption in Uzbek, Russian and English (English only where the post has it)
// a channel video's caption in one structure: the bold title, the details as a quote, the links of the bot and the channel at the end
const prettyCap = c => { const f = (t, L) => { if (!t || /<blockquote>/.test(t)) return t; const m = t.match(/^([^\n]*<\/b>[^\n]*)\n([\s\S]+)$/); if (!m) return t;
  return `${m[1]}\n<blockquote>${m[2].trim()}</blockquote>\n🤖 @ObHavo_ECMWF_bot · 📢 @osmon_obhavo`; }; return Object.fromEntries(Object.entries(c || {}).map(([L, t]) => [L, f(t, L)])); };
// 21.12.2026 16:30 (the owner: «под постом надо ставить линк канала и бота»)
const LINKS_UZ = '\n\n📣 Kanal: @osmon_obhavo\n🤖 Bot: @ObHavo_ECMWF_bot', LINKS_RU = '\n\n📣 Канал: @osmon_obhavo\n🤖 Бот: @ObHavo_ECMWF_bot';
const SPECIALS_ON = true;  // each video below goes once its build (after its `after`) is checked
const SPECIALS = [
  { id: 'smog_voiced', branch: 'explain', after: '2026-11-28T22:05:00Z', file: 'explain_{L}.mp4', vert: true, both: true, capJson: 'explain.json',
    cap: J => ({ uz: `💡 <b>${J.uz}</b>\n30 soniyada tushuntiramiz — ovozli.`, ru: `💡 <b>${J.ru}</b>\nОбъясняем за 30 секунд — с озвучкой.` }) },
  { id: 'enso1', branch: 'enso', after: '2026-11-28T17:56:00Z', file: 'enso_{L}.mp4', cap: {
    uz: '🌊 <b>El Niño 2026: Tinch okeani qizimoqda</b>\nOkean suvi odatdagidan +4°C gacha issiq. Kuchli El Niño bahorgacha davom etishi kutilmoqda (NOAA). Bu O‘zbekiston uchun nimani anglatadi — videoda.',
    ru: '🌊 <b>Эль-Ниньо 2026: Тихий океан нагревается</b>\nВода теплее нормы до +4°C. Сильный Эль-Ниньо продержится до весны (NOAA). Что это значит для Узбекистана — в видео.' } },
];
async function specNote(env, key, text) {  // the owner learns WHY a channel post did not go out (once per reason and day)
  try { const admin = await kv(env, 'admin'), k = `specnote_${new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10)}_${key}`; if (!admin || (await kv(env, k))) return; await setKv(env, k, '1'); await tg(env, 'sendMessage', { chat_id: +admin, text, disable_notification: true }); } catch (e) { console.log('specNote', e && e.message); }
}
async function specTick(env) {
  if (!SPECIALS_ON || !env.DB) return; await db(env);
  const hr = new Date(Date.now() + TZ * 3600e3).getUTCHours(), quiet = hr >= 22 || hr < 8;
  let budget = 30;
  // «Dunyoda ob-havo»: every day, once the day's build of the "world" branch is there (from 17:00 Tashkent)
  const now = new Date(Date.now() + TZ * 3600e3), day = now.toISOString().slice(0, 10), MO = { en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'] };
  const dd = now.getUTCDate(), mm = now.getUTCMonth();
  const daily = now.getUTCHours() * 60 + now.getUTCMinutes() >= 1190 ? [{ id: 'world7_' + day, branch: 'world7', file: 'world_wx_{L}.mp4', after: new Date(Date.parse(day + 'T00:00:00Z') - TZ * 3600e3).toISOString(), cap: {
    uz: `🌍 <b>Dunyo · 7 kun · ${dd} ${MO.uz[mm]}</b>\nSiklonlar va antisiklonlar, yog‘in va qor, momaqaldiroq — har 3 soatda. ECMWF IFS.` + LINKS_UZ,
    ru: `🌍 <b>Мир · 7 дней · ${dd} ${MO.ru[mm]}</b>\nЦиклоны и антициклоны, осадки и снег, грозы — каждые 3 часа. ECMWF IFS.`,
    en: `🌍 <b>The world · 7 days · ${dd} ${MO.en[mm]}</b>\nCyclones and anticyclones, rain and snow, thunderstorms — every 3 hours. ECMWF IFS.` } }] : [];
  // 21.12.2026 (the owner): «весь мир циклон и антициклон, как в BBC, с комментариями» — the cyclones film goes first, at 19:30; the world, Europe and Asia 15-day films no longer go
  // 21.12.2026 13:52 (the owner: «поставь на ежедневную основу отправку в канал про циклоны короткими комментариями … отправь сегодняшнюю»): every day at 19:30,
  // the channel only, the caption with the film's short Uzbekistan comments (world_pr_cap_uz.json); today at once
  if (now.getUTCHours() * 60 + now.getUTCMinutes() >= (day === '2026-12-21' ? 840 : 1170)) daily.unshift({ id: 'world7pr_' + day, branch: 'world7', file: 'world_pr_{L}.mp4', chanOnly: true, enFile: true, capJson: ['world_pr_cap_uz.json', 'world_pr_cap_ru.json', 'world_pr_cap_en.json'], after: new Date(Date.parse(day + 'T00:00:00Z') - TZ * 3600e3).toISOString(), cap: J => { const ls_ = L => ((J && J[L] && J[L].lines) || []).map(x => '• ' + x).join('\n'), ln = ls_('ru'), lu = ls_('uz'), le = ls_('en');
    return { uz: `🌀 <b>Siklonlar va antisiklonlar · ${dd} ${MO.uz[mm]}</b>` + (lu ? `\n\n<b>O‘zbekiston:</b>\n${lu}` : '') + `\n\nDunyo bo‘ylab bosim markazlari va O‘zbekistondagi hafta — video ichida izohlar bilan. ECMWF IFS.` + LINKS_UZ,
      en: `🌀 <b>Cyclones and anticyclones · ${dd} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][mm] || ''}</b>` + (le ? `\n\n<b>Uzbekistan:</b>\n${le}` : '') + `\n\nPressure centres around the world and the week in Uzbekistan — with comments in the video. ECMWF IFS.\n\n📣 Channel: @osmon_obhavo\n🤖 Bot: @ObHavo_ECMWF_bot`,
      ru: `🌀 <b>Циклоны и антициклоны · ${dd} ${MO.ru[mm]}</b>` + (ln ? `\n\n<b>Узбекистан:</b>\n${ln}` : '') + `\n\nЦентры давления по миру и неделя в Узбекистане — с комментариями в видео. ECMWF IFS.` + LINKS_RU }; } });
  const all = [];
  if (now.getUTCHours() * 60 + now.getUTCMinutes() >= 1215 && [1, 3, 5].includes(now.getUTCDay())) daily.push({ id: 'expl_' + day,   // 20.12.2026: Mon, Wed, Fri
    branch: 'explain', file: 'explain_{L}.mp4', vert: true, both: true, after: new Date(Date.parse(day + 'T00:00:00Z') - TZ * 3600e3).toISOString(),
    capJson: 'explain.json', cap: J => ({ uz: `💡 <b>${J.uz}</b>\n30 soniyada tushuntiramiz — ovozli.`, ru: `💡 <b>${J.ru}</b>\nОбъясняем за 30 секунд — с озвучкой.`, en: `💡 <b>${J.en || J.ru}</b>\nExplained in 30 seconds — the video is voiced in Uzbek.` }) });
  { // the vertical short by provinces, hour by hour: in the morning today's daytime (07:30), in the evening tonight (18:30) — the channel and everyone with notifications on
    const mi = now.getUTCHours() * 60 + now.getUTCMinutes(), t00 = Date.parse(day + 'T00:00:00Z') - TZ * 3600e3;
    const sc = (uz, ru, en) => ({ en: `🎬 <b>${en}</b>\nHour-by-hour temperature and precipitation — for every region.`, uz: `🎬 <b>${uz}</b>\nSoatma-soat harorat va yog‘in — har bir viloyat uchun.`, ru: `🎬 <b>${ru}</b>\nТемпература и осадки по часам — для каждой области.` });
    if (mi >= 460 && mi < 720) daily.push({ id: 'short_m_' + day,   // 20.12.2026: 07:40
    branch: 'extra', file: 'short_{L}.mp4', vert: true, audience: 'notif', after: new Date(t00).toISOString(), cap: sc('Bugun kunduzi 14 viloyatda', 'Сегодня днём в 14 областях', 'Today by day in 14 regions') });
    if (mi >= 1120 && mi < 1320) daily.push({ id: 'short_e_' + day,   // 20.12.2026: 18:40, tonight
    branch: 'extra', file: 'short_{L}.mp4', vert: true, audience: 'notif', after: new Date(t00 + 12 * 3600e3).toISOString(), cap: sc('Bugun kechasi 14 viloyatda', 'Сегодня ночью в 14 областях', 'Tonight in 14 regions') });
  }
  if (false) daily.push({ id: 'uz7_' + day, branch: 'uz7', file: 'uz7_{L}.mp4', vert: false, both: true, audience: 'notif', after: new Date(Date.parse(day + 'T00:00:00Z') - TZ * 3600e3).toISOString(),
    cap: { uz: '🟢 <b>Yog‘ingarchilik ehtimoli va harorat · 7 kun</b>\nButun O‘zbekiston bo‘yicha: yomg‘ir, qor, harorat va shamol — 5 ta model, 198 ta prognoz varianti.', ru: '🟢 <b>Вероятность осадков и температура · 7 дней</b>\nПо всему Узбекистану: дождь, снег, температура и ветер — 5 моделей, 198 вариантов прогноза.' } });
  // 21.12.2026 15:45 (the owner: «после того как будет готово видео, его нужно заменить в канале, а старую версию удалить отовсюду»): once the fixed cyclones film is built,
  // today's first post is deleted from the channel and posted again from the new build (the bot's buttons read the branch, so they get the new film by themselves)
  if (!(await kv(env, 'links_pr_1221')) && (await kv(env, 'repost_pr_1221'))) {   // today's cyclones post: the links put under it
    const st_ = JSON.parse((await kv(env, 'spec_world7pr_2026-12-21')) || '{}'), mid = st_.mid && st_.mid.uz, cu = st_.cap && st_.cap.uz;
    if (mid && cu) { const r = await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: mid, caption: cu.includes('@osmon_obhavo') ? cu : cu + LINKS_UZ, parse_mode: 'HTML', reply_markup: chanKb('world7pr') }); budget--;
      if (r.ok || /not modified/.test(r.description || '')) await setKv(env, 'links_pr_1221', '1'); }
  }
  // 21.12.2026 18:07 (the owner: «через бот отправь новую версию мне»): each new film to the owner once its build is out — one per tick (the subrequest budget)
  { const adm_ = await kv(env, 'admin'), PV = [['prev_radar_1221', 'radar', '2026-12-21T13:10:00Z'], ['prev_tour_wx_1221', 'tour', '2026-12-21T12:55:00Z'], ['prev_tour_tw_1221', 'tour', '2026-12-21T12:55:00Z'], ['prev_tour_wd_1221', 'tour', '2026-12-21T12:55:00Z'], ['prev_rtour_wx_1222', 'rtour', '2026-12-21T19:30:00Z'], ['prev_rtour_tw_1222', 'rtour', '2026-12-21T19:30:00Z'], ['prev_rtour_wd_1222', 'rtour', '2026-12-21T19:30:00Z']];
    for (const [k_, br_, af_] of adm_ ? PV : []) {
      if (await kv(env, k_)) continue;
      const b_ = await ghApi(env, `branches/${br_}`).then(r => r.ok ? r.json() : null).catch(() => null); budget--;
      if (!b_ || !b_.commit || Date.parse(b_.commit.commit.committer.date) < Date.parse(af_)) continue;
      await setKv(env, k_, 'sending'); let r_ = { ok: false };
      if (br_ === 'radar') { const info = await radarInfo(env, true); if (info && info.meta.analysis) { await tg(env, 'sendMessage', { chat_id: adm_, text: '🆕 Новая версия поста «Радар» (как он будет выглядеть в канале, кнопки «Русский» / «English» работают):' }); r_ = await radarUzPost(env, info, adm_, day, true); } }
      else { const p_ = k_.split('_')[2]; if (p_ === 'wx') await tg(env, 'sendMessage', { chat_id: adm_, text: br_ === 'rtour' ? '🆕 Радар «Мир → Азия → Узбекистан · 72 часа» (внизу у Узбекистана — динамика по Ташкенту): осадки, температура, ветер.' : '🆕 Новые видео «Мир → Европа → Азия → Узбекистан · 7 дней»: осадки, температура, ветер.' }); r_ = await tourSend(env, adm_, 'uz', p_); }
      await setKv(env, k_, r_ && r_.ok ? 'done' : ''); budget -= 4; break;
    } }
  // 21.12.2026 18:01 (the owner: «мне нужно видео на узбекском и снизу кнопки на русский и английский»): if today's post went out in Russian, it is posted again in Uzbek
  if (!(await kv(env, 'repost_pr_ru_1221'))) await setKv(env, 'repost_pr_ru_1221', 'skipped');   // the Russian repost is cancelled
  if (!(await kv(env, 'repost_pr_uz_1221'))) {   // once the film is built with its English version: the post again, Uzbek, with «Русский» / «English» (text + video)
    const b7 = await ghApi(env, 'branches/world7').then(r => r.ok ? r.json() : null).catch(() => null); budget--;
    if (b7 && b7.commit && Date.parse(b7.commit.commit.committer.date) > Date.parse('2026-12-21T13:10:00Z')) { const old = JSON.parse((await kv(env, 'spec_world7pr_2026-12-21')) || '{}'), mid = old.mid && (old.mid.uz || old.mid.ru);
      if (mid) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: mid }).catch(() => {}); await setKv(env, 'spec_world7pr_2026-12-21', '{}'); budget--;
      await setKv(env, 'repost_pr_uz_1221', new Date().toISOString()); }
  }
  // 21.12.2026 17:58 (the owner: «видео циклонов поменяешь?»): today's Uzbek cyclones post is deleted from the channel and posted again in Russian (S.chanRu)
  if ((await kv(env, 'repost_pr_1221')) && !(await kv(env, 'repost_pr_ru_1221'))) {
    const old = JSON.parse((await kv(env, 'spec_world7pr_2026-12-21')) || '{}'), mid = old.mid && (old.mid.uz || old.mid.ru);
    if (mid) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: mid }).catch(() => {});
    await setKv(env, 'spec_world7pr_2026-12-21', '{}'); await setKv(env, 'repost_pr_ru_1221', new Date().toISOString()); budget--;
    const admin = await kv(env, 'admin'); if (admin) await tg(env, 'sendMessage', { chat_id: admin, text: `🔁 «Циклоны и антициклоны»: узбекский пост ${mid ? 'удалён из канала' : 'не найден'}, сейчас уходит русская версия.` }).catch(() => {});
  }
  if (!(await kv(env, 'repost_pr_1221'))) {
    const b = await ghApi(env, 'branches/world7').then(r => r.ok ? r.json() : null).catch(() => null); budget--;
    if (b && b.commit && Date.parse(b.commit.commit.committer.date) > Date.parse('2026-12-21T10:50:00Z')) {
      const old = JSON.parse((await kv(env, 'spec_world7pr_2026-12-21')) || '{}'), mid = old.mid && old.mid.uz;
      if (mid) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: mid }).catch(() => {});
      await setKv(env, 'spec_world7pr_2026-12-21', '{}'); await setKv(env, 'repost_pr_1221', new Date().toISOString());
      const admin = await kv(env, 'admin'); if (admin) await tg(env, 'sendMessage', { chat_id: admin, text: `🔁 Видео «Циклоны и антициклоны» пересобрано: старый пост ${mid ? 'удалён из канала' : 'в канал не попадал'}, новый уходит сейчас.` }).catch(() => {});
    }
  }
  for (const S of [...SPECIALS, ...daily]) { const st0 = JSON.parse((await kv(env, 'spec_' + S.id)) || '{}'); if (!st0.done) all.push([S, st0]); }
  all.sort((a, b) => (a[1].fid ? 1 : 0) - (b[1].fid ? 1 : 0));  // a new video reaches the channel first, before the users' batches of an older one
  for (const [S, st] of all) {
    if (!st.fid) {  // the channel first (uz); its file id serves everyone after
      const b = await ghApi(env, `branches/${S.branch}`).then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; budget--;
      if (!sha || (S.after && Date.parse(b.commit.commit.committer.date) < Date.parse(S.after))) { if (/^(short_|uz7_|world_|expl_)/.test(S.id)) await specNote(env, S.id + '_wait', `⏳ Пост «${S.id}» ждёт сборку: ветка ${S.branch} ${sha ? 'от ' + b.commit.commit.committer.date.slice(0, 16) + 'Z, нужна после ' + S.after.slice(0, 16) + 'Z' : 'не найдена'}.`); continue; }  // only a build made after S.after
      if (typeof S.cap === 'function') { const gj = f => fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/${f}`).then(r => r.ok ? r.json() : null).catch(() => null);
        let J; if (Array.isArray(S.capJson)) { J = {}; for (const f of S.capJson) { J[(f.match(/_(uz|ru|en)\.json$/) || [])[1]] = await gj(f); budget--; } if (!J.uz && !J.ru) continue; } else { J = await gj(S.capJson); budget--; if (!J) continue; }
        st.cap = S.cap(J); }
      st.fid = {};
      const c0 = st.cap || S.cap, ek = S.id.split('_')[0];
      let sgx = ''; if (/^short_m_/.test(S.id)) {  // «today in 14 regions»: the day's signals go into the caption itself
        const A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(x => x.ok ? x.json() : null).catch(() => null); budget--;
        const nm = a => a.name.ru === 'Ташкент' ? ['Toshkent sh.', 'г. Ташкент'] : a.name.ru === 'Ташкентская обл.' ? ['Toshkent vil.', 'Ташкентская обл.'] : [String(a.name.uz || a.name.ru).replace(/ viloyati$/, ''), String(a.name.ru).replace(/ обл\.$/, '')];
        sgx = A && A.adm1 ? { uz: signalsL(A, 0, 'uz'), ru: signalsL(A, 0, 'ru'), en: signalsL(A, 0, 'en') } : ''; void nm;
      }
      const capL = L => [(c0 || {})[L] || '', sgx ? sgx[L] : ''].filter(Boolean).join('\n\n');
      await langKeep(env, ek, 'ru', capL('ru'), [`https://raw.githubusercontent.com/${REPO}/${sha}/${S.file.replace('{L}', 'ru')}`]); if (c0 && c0.en) await langKeep(env, ek, 'en', capL('en'), S.enFile ? [`https://raw.githubusercontent.com/${REPO}/${sha}/${S.file.replace('{L}', 'en')}`] : []);
      const CL = S.chanRu ? 'ru' : 'uz';   // 21.12.2026 17:46 (the owner: «на русском языке писать надо»): the cyclones post goes to the channel in Russian
      for (const L of ['uz', 'ru']) {
        const url = `https://raw.githubusercontent.com/${REPO}/${sha}/${S.file.replace('{L}', L)}`;
        const cp = prettyCap(st.cap || S.cap), wh = S.vert ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 };
        const r = await tg(env, 'sendVideo', L === CL ? { chat_id: CHAN, video: url, supports_streaming: true, ...wh, caption: capL(CL), parse_mode: 'HTML', nosig: true, reply_markup: chanKb(ek) }
          : { chat_id: await kv(env, 'admin'), video: url, supports_streaming: true, ...wh, caption: CL === 'ru' ? capL('uz') : cp.ru, parse_mode: 'HTML', disable_notification: true }); budget--;
        let r_ = r; if (!r_.ok && /HTTP URL content|too big|file is too/i.test(r_.description || '')) {   // 21.12.2026: Telegram fetches only ≤ 20 MB by link — a bigger film is uploaded (≤ 50 MB)
          r_ = await sendBranchVideo(env, L === CL ? CHAN : await kv(env, 'admin'), url, L === CL ? capL(CL) : (CL === 'ru' ? capL('uz') : cp.ru), L === CL ? chanKb(ek) : null, `${S.id}_${L}.mp4`); budget -= 2; }  // the channel: ONE video; the Russian one goes to the owner (its file id serves the users)
        const v = r_.ok && (r_.result.video || r_.result.document); if (v) { st.fid[L] = v.file_id; if (L === CL) (st.mid = st.mid || {}).uz = r_.result.message_id;
          } else { console.log('spec', S.id, L, r_.description); await specNote(env, S.id + '_' + L + '_err', `⚠️ Пост «${S.id}» (${L}) не отправлен ${L === CL ? 'в канал' : 'вам (копия на втором языке)'}: ${r_.description || 'нет ответа Telegram'}${/HTTP URL content/.test(r_.description || '') ? ' — видео нет в сборке или оно больше 50 МБ' : ''}.`); await setKv(env, 'spec_err_' + S.id, `${L}: ${r.description || 'no answer'} @${new Date().toISOString().slice(11, 16)}Z`); }
      }
      if (!st.fid[CL]) { delete st.fid; continue; }
      st.after = 0; if (S.chanOnly) st.done = 1; await setKv(env, 'spec_' + S.id, JSON.stringify(st));
      if (S.chanOnly) continue;
    }
    const admin = +(await kv(env, 'admin') || 0);
    const q = S.audience === 'notif' ? "SELECT n.chat_id AS chat_id, COALESCE(u.lang, MAX(n.lang)) AS lang FROM notif n LEFT JOIN users u ON u.chat_id = n.chat_id WHERE n.chat_id > ?1 GROUP BY n.chat_id ORDER BY n.chat_id LIMIT ?2"
      : 'SELECT chat_id, lang FROM users WHERE chat_id > ?1 ORDER BY chat_id LIMIT ?2';
    const want = Math.max(0, budget - 1), rows = want ? ((await env.DB.prepare(q).bind(st.after || 0, want).all()).results || []) : [];
    for (const u of rows) {
      st.after = u.chat_id; if (u.chat_id === admin || u.chat_id <= 0) continue; if (!(await canNotify(env, u.chat_id))) continue;
      const L = u.lang === 'uz' ? 'uz' : 'ru', fid = st.fid[L] || st.fid.uz;
      await tg(env, 'sendVideo', { chat_id: u.chat_id, video: fid, supports_streaming: true, caption: (st.cap || S.cap)[L], parse_mode: 'HTML', disable_notification: quiet }).catch(() => null);
      budget--;
    }
    if (want && rows.length < want) st.done = true;
    await setKv(env, 'spec_' + S.id, JSON.stringify(st));
    if (budget <= 2) break;
  }
  // the new keyboard for the rest of the users goes LAST and only from what is left of this run's budget (the Workers free plan: 50 subrequests a run) — the posts above are never starved by it
  await kbResetAll(env, Math.min(10, Math.floor(Math.max(0, budget - 4) / 4))).catch(e => console.log('kbResetAll', e && e.message));
}
// the channel's rubrics from the "climate" and "explain" branches: «Bu kun tarixda» every day at 10:00, «Oy yakuni» on the 1st at 09:00,
// the 30-second explainer on Wednesdays at 19:00 — each once, when its build of the day is on the branch
const RUBRIC_FROM = '2026-11-29', HIST_ON = false;  // «Bu kun tarixda»: from the stations' observations since 30.11 (no longer the ERA5 grid)  // the first day the rubrics go out (the first issues are shown to the owner before)
// the city meteograms (branch "mgram", tools/meteogram_cities.py): at 12:00 the channel gets them as video albums (uz, then ru), then every
// subscriber with notifications on gets the video of the city nearest to their saved place (Tashkent if none), in their language
async function mgramTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), hr = now.getUTCHours(), day = now.toISOString().slice(0, 10);
  if (hr < 12 && day !== '2026-11-29') return;
  const key = 'mgv_' + day, st = JSON.parse((await kv(env, key)) || '{}'); if (st.done) return;
  const save = () => setKv(env, key, JSON.stringify(st)), raw = f => `https://raw.githubusercontent.com/${REPO}/${st.sha}/${f}`;
  if (!st.sha) {
    const b = await ghApi(env, 'branches/mgram').then(r => r.ok ? r.json() : null).catch(() => null);
    if (!b || !b.commit || Date.parse(b.commit.commit.committer.date) < Date.parse(day === '2026-11-29' ? '2026-11-29T09:45:00Z' : day + 'T00:00:00Z') - (day === '2026-11-29' ? 0 : TZ * 3600e3)) return;  // today: the 7-day video build
    const sha0 = b.commit.sha; st.sha = sha0; const J = await fetch(raw('mgcities.json')).then(r => r.ok ? r.json() : null).catch(() => null); if (!J || !J.cities || !J.cities.length) { st.sha = null; return; }
    if (!J.all && day !== '2026-11-29') { st.sha = null; return; }  // a build without the one big video (the old code): wait for the new one
    st.cities = J.cities.map(c => [c.id, c.uz, c.ru, c.lat, c.lon]); st.step = 0; st.fid = { uz: {}, ru: {} }; st.last = 0; await save();
  }
  const CAP = { uz: '📈 <b>Viloyatlar: 7 kun soatma-soat</b>\nHarorat, shamol, bulutlar balandlik bo‘yicha, bosim va yog‘in — har bir viloyat markazi uchun. Botda — sizning shahringiz.',
    ru: '📈 <b>Области: 7 дней по часам</b>\nТемпература, ветер, облака по высоте, давление и осадки — для каждого областного центра. В боте — ваш город.' };
  if (!st.step) { st.step = 2; await save(); }  // 07.12.2026: not in the channel any more
  while (st.step < 2) {  // the channel: ONE video with every city — uz first, then ru (without sound)
    const L = st.step === 0 ? 'uz' : 'ru';
    const r = await tg(env, 'sendVideo', { chat_id: CHAN, disable_notification: L === 'ru', video: raw(`mg_all_${L}.mp4`), supports_streaming: true, width: 1920, height: 1080, caption: CAP[L], parse_mode: 'HTML' });
    if (!r.ok) { console.log('mgram chan', L, r.description); return; }
    st.step++; await save();
  }
  const rows = (await env.DB.prepare('SELECT n.chat_id AS chat_id, COALESCE(u.lang, MAX(n.lang)) AS lang, w.lat AS lat, w.lon AS lon FROM notif n LEFT JOIN users u ON u.chat_id = n.chat_id LEFT JOIN watch w ON w.chat_id = n.chat_id WHERE n.chat_id > ?1 GROUP BY n.chat_id ORDER BY n.chat_id LIMIT 8').bind(st.last || 0).all()).results;
  if (!rows.length) { st.done = 1; await save(); return; }
  const quiet = hr >= 22 || hr < 8;
  for (const u of rows) {
    const L = u.lang === 'uz' ? 'uz' : 'ru'; let c = st.cities[0];
    if (u.lat != null && u.lon != null) { let bd = 1e9; for (const x of st.cities) { const d = Math.hypot(x[3] - u.lat, (x[4] - u.lon) * Math.cos(u.lat * Math.PI / 180)); if (d < bd) { bd = d; c = x; } } if (bd > 6) c = st.cities[0]; }
    const fid = st.fid[L][c[0]] || raw(`mg_${c[0]}_${L}.mp4`);  // the city's own video: by link the first time, then by file id
    if (fid) { const r = await tg(env, 'sendVideo', { chat_id: u.chat_id, video: fid, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML', disable_notification: quiet, reply_markup: { inline_keyboard: [[{ text: L === 'uz' ? '📈 Boshqa shahar' : '📈 Другой город', callback_data: `MG:${L}:list` }]] },
      caption: L === 'uz' ? `📈 <b>${c[1]}: 7 kun soatma-soat</b>\nHarorat, shamol, bulutlar, bosim va yog‘in — har 3 soat.` : `📈 <b>${c[2]}: 7 дней по часам</b>\nТемпература, ветер, облака, давление и осадки — каждые 3 часа.` });
      if (!r.ok) console.log('mgram user', u.chat_id, r.description); else if (r.result && r.result.video && typeof fid === 'string' && fid.startsWith('http')) st.fid[L][c[0]] = r.result.video.file_id; }
    st.last = u.chat_id;
  }
  await save();
}
async function rubricTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), hr = now.getUTCHours(), day = now.toISOString().slice(0, 10), dd = now.getUTCDate(), mm = now.getUTCMonth();
  if (day < RUBRIC_FROM) return;
  const MOU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
  const MON = ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'];
  const f1 = v => (v > 0 ? '+' : '') + (Math.round(v * 10) / 10).toFixed(1).replace('-', '−');
  const branch = async name => { const b = await ghApi(env, `branches/${name}`).then(r => r.ok ? r.json() : null).catch(() => null); return b && b.commit ? { sha: b.commit.sha, date: Date.parse(b.commit.commit.committer.date) } : null; };
  const raw = (sha, f) => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`;
  const todayStart = Date.parse(day + 'T00:00:00Z') - TZ * 3600e3;
  if ((hr >= 10 || (dd === 1 && hr >= 9)) && (!(await kv(env, 'hist_' + day)) || (dd === 1 && !(await kv(env, 'month_' + day))))) {
    const b = await branch('climate');
    if (b && b.date >= todayStart) {
      if (HIST_ON && hr >= 10 && !(await kv(env, 'hist_' + day))) {
        const J = await fetch(raw(b.sha, 'history.json')).then(r => r.ok ? r.json() : null).catch(() => null);
        if (J && J.day === day) {
          await setKv(env, 'hist_' + day, '1');
          const MOR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
          const NM = { tashkent: ['Toshkent', 'Ташкент'], nurafshon: ['Toshkent viloyati', 'Ташкентская обл.'], samarkand: ['Samarqand', 'Самарканд'], bukhara: ['Buxoro', 'Бухара'], andijan: ['Andijon', 'Андижан'],
            fergana: ['Farg‘ona', 'Фергана'], namangan: ['Namangan', 'Наманган'], karshi: ['Qarshi', 'Карши'], termez: ['Termiz', 'Термез'], jizzakh: ['Jizzax', 'Джизак'], gulistan: ['Guliston', 'Гулистан'],
            navoi: ['Navoiy', 'Навои'], urgench: ['Urganch', 'Ургенч'], nukus: ['Nukus', 'Нукус'] };
          const R = J.records, ids = Object.keys(R).filter(k => NM[k] && R[k] && J.src === 'stations'), best = (k, lo) => ids.filter(i => R[i][k] && R[i][k][0] != null).sort((x, y) => lo ? R[x][k][0] - R[y][k][0] : R[y][k][0] - R[x][k][0])[0];
          const hot = best('tx'), cold = best('tn', true), sn = best('sd'), r0 = v => (v >= 0.5 ? '+' : '') + String(Math.round(v)).replace('-', '−'), t = R.tashkent, ru = v => f1(v).replace('.', ',');
          const line = (L, i, k, unit) => `${NM[i][L]}, ${k === 'sd' ? Math.round(R[i][k][0]) : (L ? ru(R[i][k][0]) : f1(R[i][k][0]))}${unit} (${R[i][k][1]})`;
          const snowUz = sn && R[sn].sd[0] >= 1 ? `\n❄️ Eng qalin qor — ${line(0, sn, 'sd', ' sm')}` : '', snowRu = sn && R[sn].sd[0] >= 1 ? `\n❄️ Самый глубокий снег — ${line(1, sn, 'sd', ' см')}` : '';
          const cap = `📜 <b>Bu kun tarixda · ${dd} ${MOU[mm]}</b>\n1979-yildan beri shu kuni O‘zbekiston meteostansiyalarida:\n🔥 Eng issiq — ${line(0, hot, 'tx', '°')}\n🥶 Eng sovuq — ${line(0, cold, 'tn', '°')}${snowUz}\n🏙 Toshkent: ${f1(t.tx[0])}° (${t.tx[1]}) dan ${f1(t.tn[0])}° (${t.tn[1]}) gacha\n🌤 Bugun Toshkentda: ${r0(J.today[1])}°…${r0(J.today[0])}°`
            + `\n\n📜 <b>Этот день в истории · ${dd} ${MOR[mm]}</b>\nС 1979 года в этот день на метеостанциях Узбекистана:\n🔥 Теплее всего — ${line(1, hot, 'tx', '°')}\n🥶 Холоднее всего — ${line(1, cold, 'tn', '°')}${snowRu}\n🏙 Ташкент: от ${ru(t.tn[0])}° (${t.tn[1]}) до ${ru(t.tx[0])}° (${t.tx[1]})\n🌤 Сегодня в Ташкенте: ${r0(J.today[1])}°…${r0(J.today[0])}°\n\n<i>Meteostansiyalar kuzatuvi · Наблюдения метеостанций: O‘zgidromet / Узгидромет (NOAA GHCN-Daily, GSOD)</i>`;
          const r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media: [{ type: 'photo', media: raw(b.sha, 'history_uz.png'), caption: cap, parse_mode: 'HTML' }, { type: 'photo', media: raw(b.sha, 'history_ru.png') }] });
          if (!r.ok) { console.log('hist', r.description); await setKv(env, 'hist_' + day, ''); }
        }
      }
      if (false && dd === 1 && hr >= 9 && !(await kv(env, 'month_' + day))) {
        const J = await fetch(raw(b.sha, 'month.json')).then(r => r.ok ? r.json() : null).catch(() => null), pm = (mm + 11) % 12;
        if (J && +J.month.slice(5, 7) === pm + 1) {
          await setKv(env, 'month_' + day, '1'); const a = J.avg;
          const cap = `📊 <b>${MON[pm]} yakuni</b>\nO‘zbekiston bo‘yicha ${MOU[pm]} odatdagidan ${f1(Math.abs(a.dt))}° ${a.dt >= 0 ? 'issiq' : 'sovuq'} o‘tdi, yog‘in me’yorning ${Math.round(a.ppct)}% i. Viloyatlar bo‘yicha — rasmda.\n<i>Me’yor — 1991–2020, ERA5</i>`;
          const r = await tg(env, 'sendPhoto', { chat_id: CHAN, photo: raw(b.sha, 'month_uz.png'), caption: cap, parse_mode: 'HTML' }); if (!r.ok) { console.log('month', r.description); await setKv(env, 'month_' + day, ''); }
        }
      }
    }
  }
}
// one message wave to everyone who turned on the automatic forecast (subs, notif): this week's forecast video, the El Niño explainer
// (branch explain-elnino, voiced) and an invitation to the channel; from 08:00, a few people per run, each person once (meta blast1_after)
const BLAST = { id: 'blast1', from: 8, inv: {
  uz: '📢 <b>Osmon kanaliga qo‘shiling!</b>\nHar kuni: 14 viloyat ob-havosi, dunyo ob-havosi, «Bu kun tarixda», qisqa ovozli tushuntirishlar va Yandex xaritada 7 kunlik prognoz.',
  ru: '📢 <b>Подпишитесь на канал Osmon!</b>\nКаждый день: погода по 14 областям, погода в мире, «Этот день в истории», короткие объяснялки с озвучкой и прогноз на 7 дней на Яндекс Карте.' } };
async function blastTick(env) {
  if (!env.DB) return; await db(env);
  const now = new Date(Date.now() + TZ * 3600e3), hr = now.getUTCHours(); if (hr < BLAST.from || hr >= 22) return;
  const st = JSON.parse((await kv(env, BLAST.id)) || '{}'); if (st.done) return;
  if (!st.fid) {  // the El Niño explainer: its file ids, sent once to the admin
    const b = await ghApi(env, 'branches/explain-elnino').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; if (!sha) return;
    st.fid = {}; const admin = await kv(env, 'admin');
    for (const L of ['uz', 'ru']) { const r = await tg(env, 'sendVideo', { chat_id: admin, video: `https://raw.githubusercontent.com/${REPO}/${sha}/explain_${L}.mp4`, supports_streaming: true, width: 1080, height: 1920, disable_notification: true }); if (r.ok && r.result.video) st.fid[L] = r.result.video.file_id; }
    if (!st.fid.uz) return; st.after = 0; await setKv(env, BLAST.id, JSON.stringify(st));
  }
  const rows = (await env.DB.prepare("SELECT chat_id, MAX(lang) AS lang FROM (SELECT chat_id, lang FROM subs WHERE type = 'private' UNION ALL SELECT chat_id, lang FROM notif WHERE chat_id > 0) WHERE chat_id > ?1 GROUP BY chat_id ORDER BY chat_id LIMIT 6").bind(st.after || 0).all()).results || [];
  if (!rows.length) { st.done = true; await setKv(env, BLAST.id, JSON.stringify(st)); return; }
  const mon = (() => { const t = now.toISOString().slice(0, 10), dow = new Date(t + 'T12:00:00Z').getUTCDay() || 7; return dAdd(t, 1 - dow); })();
  for (const u of rows) {
    st.after = u.chat_id; await setKv(env, BLAST.id, JSON.stringify(st));  // each person once, even if a send fails if (!(await canNotify(env, u.chat_id))) continue;
    const L = u.lang === 'uz' ? 'uz' : 'ru';
    try {
      await weekDays(env, u.chat_id, L, mon);
      await tg(env, 'sendVideo', { chat_id: u.chat_id, video: st.fid[L] || st.fid.uz, supports_streaming: true, caption: L === 'uz' ? '🌊 <b>El Niño nima?</b> — 30 soniyada, ovozli.' : '🌊 <b>Что такое Эль-Ниньо?</b> — за 30 секунд, с озвучкой.', parse_mode: 'HTML' });
      await tg(env, 'sendMessage', { chat_id: u.chat_id, text: BLAST.inv[L], parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: L === 'uz' ? '📢 Kanalga o‘tish' : '📢 Перейти в канал', url: 'https://t.me/osmon_obhavo' }]] } });
    } catch (e) { console.log('blast', u.chat_id, e && e.message); if (/subrequests/i.test(String(e && e.message))) break; }
  }
}
// GitHub's own schedules start late (often by hours) or not at all: the bot (Cloudflare's cron is on time) starts the daily builds itself,
// each once a day at its time, so the videos are ready before they are due
const STARTS = [['chan72.yml', 6 * 60 + 2], ['hazard.yml', 17 * 60 + 20], ['ustory.yml', 17 * 60 + 35], ['extra.yml', 5 * 60 + 5], ['climate.yml', 8 * 60 + 5], ['meteogram.yml', 10 * 60 + 40], ['extra.yml', 16 * 60 + 5, 'pm'], ['explain.yml', 17 * 60 + 5], ['fog.yml', 5 * 60 + 20, 'am'], ['fog.yml', 12 * 60 + 20, 'noon'], ['fog.yml', 20 * 60 + 15, 'eve']];  // fog: GitHub's own 3-hour schedule runs ~3 times a day only — the bot starts it before the 21:10 post itself
async function startTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), mi = now.getUTCHours() * 60 + now.getUTCMinutes(), day = now.toISOString().slice(0, 10);
  { const dd = now.getUTCDate(), ym = day.slice(0, 7), rk = `start_rean_${ym}`;  // the month's reanalysis: GitHub's own schedule (the 7th, 08:17) is sometimes skipped — the bot starts it itself on the 7th–9th, once a month
    if (dd >= 7 && dd <= 9 && mi >= 540 && !(await kv(env, rk))) { await setKv(env, rk, '1'); await ghApi(env, 'actions/workflows/reanalysis.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main' }), headers: { 'content-type': 'application/json' } }).catch(() => null); } }
  for (const [wf, at, tag] of STARTS) {
    if (mi < at || mi > at + 120) continue;
    const key = `start_${wf}_${tag || ''}_${day}`, st = await kv(env, key);
    if (st === '2') continue;
    if (st === '1') {  // started: an hour later, no fresh build on its branch → start once more (a failed run)
      if (mi < at + 60) continue;
      const br = { 'extra.yml': 'extra', 'climate.yml': 'climate', 'meteogram.yml': 'mgram', 'explain.yml': 'explain', 'world-day.yml': 'world', 'chan72.yml': 'chan72', 'satfox.yml': 'satfox', 'hazard.yml': 'hazard', 'ustory.yml': 'ustory' }[wf];
      const b = await ghApi(env, `branches/${br}`).then(r => r.ok ? r.json() : null).catch(() => null);
      const t0 = Date.parse(day + 'T00:00:00Z') - TZ * 3600e3 + at * 60e3;
      if (b && b.commit && Date.parse(b.commit.commit.committer.date) >= t0) { await setKv(env, key, '2'); continue; }
      await setKv(env, key, '2');
    } else await setKv(env, key, '1');
    const r = await ghApi(env, `actions/workflows/${wf}/dispatches`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ref: 'main' }) });
    console.log('start', wf, r.status);
  }
}
// a second message under the video (a caption is limited to 1024 characters): every region, today and tomorrow, as quotes
const RNM = (a, L) => L === 'ru' ? (a.name.ru === 'Ташкент' ? 'г. Ташкент' : a.name.ru) : a.name.ru === 'Ташкент' ? 'Toshkent sh.' : a.name.ru === 'Ташкентская обл.' ? 'Toshkent vil.' : String(a.name.uz || a.name.ru).replace(/ (viloyati|Respublikasi)$/, '');
const DNX = { uz: ['Bugun', 'Ertaga', 'kunduz / tun'], ru: ['Сегодня', 'Завтра', 'день / ночь'], en: ['Today', 'Tomorrow', 'day / night'] };
function regRows(A, k, L, pct = true) {  // one line per region in one language: the sky, the name, day / night, the chance of precipitation
  const sg = v => (v > 0.5 ? '+' : v < -0.5 ? '−' : '') + Math.abs(Math.round(v)) + '°', ic = v => v[2] >= 60 ? (v[3] ? '❄️' : '🌧') : v[2] >= 30 ? '☁️' : '☀️';
  return A && A.adm1 ? [...A.adm1].sort(regCmp).filter(a => a.v && a.v[k]).map(a => { const v = a.v[k]; return `${ic(v)} <b>${esc(RNM(a, L))}</b> ${sg(v[1])} / ${sg(v[0])}${pct && v[2] >= 30 ? ` 💧${v[2]}%` : ''}`; }) : [];
}
const regBlock = (A, k, L, pct = true) => { const r = regRows(A, k, L, pct); return r.length ? `📍 <b>${DNX[L][k]}</b> <i>(${DNX[L][2]})</i>\n${r.join('\n')}` : ''; };
function signalsL(A, k, L) {  // the day's signals in one language
  const v = A && A.adm1 ? [...A.adm1].sort(regCmp).filter(a => a.v && a.v[k]) : []; if (!v.length) return '';
  const X = { uz: ['Qor', 'Yomg‘ir', 'Sezilarli yog‘in yo‘q', 'Tunda sovuq', 'Eng iliq', 'Bugungi signallar'], ru: ['Снег', 'Дождь', 'Без заметных осадков', 'Ночью мороз', 'Теплее всего', 'Сигналы на сегодня'], en: ['Snow', 'Rain', 'No notable precipitation', 'Frost at night', 'Warmest', 'Today’s signals'] }[L];
  const n = a => RNM(a, L).replace(/ обл\.$/, ''), ns = arr => arr.map(n).join(', '), wet = v.filter(a => a.v[k][2] >= 60), snow = wet.filter(a => a.v[k][3]), rain = wet.filter(a => !a.v[k][3]), frost = v.filter(a => a.v[k][0] < 0);
  const sg = x => (x > 0.5 ? '+' : x < -0.5 ? '−' : '') + Math.abs(Math.round(x)) + '°', hot = v.reduce((a, b) => b.v[k][1] > a.v[k][1] ? b : a), cold = v.reduce((a, b) => b.v[k][0] < a.v[k][0] ? b : a), out = [`<b>${X[5]}</b>`];
  if (snow.length) out.push(`❄️ ${X[0]}: ${ns(snow)}`); if (rain.length) out.push(`🌧 ${X[1]}: ${ns(rain)}`); if (!wet.length) out.push(`☀️ ${X[2]}`);
  if (frost.length) out.push(`🥶 ${X[3]}: ${frost.length}/14, ${n(cold)} ${sg(cold.v[k][0])}`); out.push(`🌡 ${X[4]}: ${n(hot)} ${sg(hot.v[k][1])}`);
  return out.join('\n');
}
function signalsBi(A, k, nm) {  // the day's signals in short: where rain / snow is likely, frost at night, the warmest and the coldest region
  const v = [...A.adm1].sort(regCmp).filter(a => a.v && a.v[k]); if (!v.length) return '';
  const names = (arr, i) => arr.map(a => nm(a)[i]).join(', '), wet = v.filter(a => a.v[k][2] >= 60), snow = wet.filter(a => a.v[k][3]), rain = wet.filter(a => !a.v[k][3]), frost = v.filter(a => a.v[k][0] < 0);
  const sg = x => (x > 0.5 ? '+' : x < -0.5 ? '−' : '') + Math.abs(Math.round(x)) + '°', hot = v.reduce((a, b) => b.v[k][1] > a.v[k][1] ? b : a), cold = v.reduce((a, b) => b.v[k][0] < a.v[k][0] ? b : a), out = [];
  if (snow.length) out.push(`❄️ Qor · снег: ${names(snow, 0)} · ${names(snow, 1)}`);
  if (rain.length) out.push(`🌧 Yomg‘ir · дождь: ${names(rain, 0)} · ${names(rain, 1)}`);
  if (!wet.length) out.push('☀️ Sezilarli yog‘insiz · без заметных осадков');
  if (frost.length) out.push(`🥶 Tunda sovuq · ночью мороз: ${frost.length}/14, ${nm(cold)[0]} · ${nm(cold)[1]} ${sg(cold.v[k][0])}`);
  out.push(`🌡 Eng iliq · теплее всего: ${nm(hot)[0]} · ${nm(hot)[1]} ${sg(hot.v[k][1])}`);
  return out.join('\n');
}
function repRegionsBi(A, k = 0) {  // today in every region, ONE list (numbers once), names uz · ru, the official order
  const sg = v => (v > 0.5 ? '+' : v < -0.5 ? '−' : '') + Math.abs(Math.round(v)) + '°', ic = v => v[2] >= 60 ? (v[3] ? '❄️' : '🌧') : v[2] >= 30 ? '☁️' : '☀️';
  const nm = a => a.name.ru === 'Ташкент' ? ['Toshkent sh.', 'г. Ташкент'] : a.name.ru === 'Ташкентская обл.' ? ['Toshkent vil.', 'Ташкентская обл.'] : [String(a.name.uz || a.name.ru).replace(/ viloyati$/, ''), String(a.name.ru).replace(/ обл\.$/, '')];
  if (!A.days || !A.days[k]) return '';
  const dt = new Date(A.days[k] + 'T12:00:00Z'), MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], MR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const rows = [...A.adm1].sort(regCmp).filter(a => a.v && a.v[k]).map(a => { const v = a.v[k], [u, r] = nm(a); return `${ic(v)} <b>${esc(u)}</b> · ${esc(r)} — ${sg(v[1])} / ${sg(v[0])}${v[2] >= 30 ? ` · 💧${v[2]}%` : ''}`; });
  const sig = signalsBi(A, k, nm);
  return `<b>${k ? 'Ertaga' : 'Bugun'}, ${dt.getUTCDate()}-${MU[dt.getUTCMonth()]} · ${k ? 'Завтра' : 'Сегодня'}, ${dt.getUTCDate()} ${MR[dt.getUTCMonth()]}</b>${sig ? '\n' + sig : ''}\n☀️ kunduz · день / 🌙 tun · ночь\n<blockquote expandable>${rows.join('\n')}</blockquote>\n<i>💧 yog‘in ehtimoli · вероятность осадков</i>`;
}
function repRegions(A, lang, todayOnly = false) {
  const L = lang === 'uz' || lang === 'en' ? lang : 'ru', ME = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], TR = { uz: ['Bugun', 'Ertaga', '☀️ Kunduz / 🌙 Tun', 'Belgilar: ☀️ kunduz / 🌙 tun · 💧 yog‘in ehtimoli'], ru: ['Сегодня', 'Завтра', '☀️ День / 🌙 Ночь', 'Обозначения: ☀️ день / 🌙 ночь · 💧 вероятность осадков'], en: ['Today', 'Tomorrow', '☀️ Day / 🌙 Night', 'Legend: ☀️ day / 🌙 night · 💧 chance of precipitation'] }[L], sg = v => v == null ? '–' : `${v > 0.5 ? '+' : v < -0.5 ? '−' : ''}${Math.abs(Math.round(v))}°`;
  const MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], MR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const nm = a => { let n = a.name[L] || (L === 'en' ? a.name.uz : null) || a.name.ru; if (a.name.ru === 'Ташкент') n = L === 'ru' ? 'г. Ташкент' : 'Toshkent sh.'; else if (a.name.ru === 'Ташкентская обл.') n = L === 'ru' ? 'Ташкентская обл.' : 'Toshkent vil.'; return n.replace(' viloyati', ' vil.').replace(' shahri', ' sh.').replace(' обл.', ' обл.'); };
  const ic = v => v[2] >= 60 ? (v[3] ? '❄️' : '🌧') : v[2] >= 30 ? '☁️' : '☀️';
  const blk = k => {
    if (!A.days || !A.days[k]) return '';
    const dt = new Date(A.days[k] + 'T12:00:00Z'), head = `${TR[k]}, ${WDF[L][dt.getUTCDay()].toLowerCase()}, ${dt.getUTCDate()} ${(L === 'uz' ? MU : L === 'en' ? ME : MR)[dt.getUTCMonth()].toLowerCase()}`;
    const rows = [...A.adm1].sort(regCmp).filter(a => a.v && a.v[k]).map(a => { const v = a.v[k]; return `${ic(v)} <b>${nm(a)}</b> · ${sg(v[1])} / ${sg(v[0])}${v[2] >= 30 ? ` · 💧${v[2]}%` : ''}`; });
    return `<b>${head}</b>\n${TR[2]}\n<blockquote expandable>${rows.join('\n')}</blockquote>`;
  };
  return todayOnly ? `${blk(0)}\n<i>${TR[3]}</i>` : `${blk(0)}\n\n${blk(1)}\n\n<i>${TR[3]}</i>`;
}
function repCaptionBi(A, kind, L = 'uz') {  // the channel's Sunday post: the title and today in the 14 regions, one language
  if (L === true) L = 'en';
  const T = { uz: kind === '15' ? '🎬 <b>O‘zbekiston · 15 kun · 3 soatlik qadam</b>' : '🎬 <b>Toshkent · 72 soat</b>', ru: kind === '15' ? '🎬 <b>Узбекистан · 15 дней · шаг 3 часа</b>' : '🎬 <b>Ташкент · 72 часа</b>', en: kind === '15' ? '🎬 <b>Uzbekistan · 15 days · 3-hour steps</b>' : '🎬 <b>Tashkent · 72 hours</b>' }[L];
  const k = A && A.days ? Math.max(0, A.days.indexOf(todayTZ())) : 0; return [T, regBlock(A, k, L)].filter(Boolean).join('\n\n');
}
function repCaption3(A, short, kind = '72') {
  const sg = v => `${v > 0.5 ? '+' : v < -0.5 ? '−' : ''}${Math.abs(Math.round(v))}°`, mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const MN = { uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
  const T3 = { uz: { h: '🇺🇿 <b>O‘zbekcha</b>', d: ['Bugun', 'Ertaga'], dn: '☀️ Kunduz / 🌙 Tun', rain: n => `🌧 yomg‘ir: ${n} ta viloyat`, snow: n => `❄️ qor: ${n} ta viloyat`, dry: '☀️ asosan yog‘insiz', t: kind === '15' ? '🎬 <b>O‘zbekiston · 15 kun · 3 soatlik qadam</b>' : '🎬 <b>Toshkent · 72 soat soatma-soat</b> (00:00 dan 00:00 gacha)', avg: 'O‘rtacha — 14 viloyat bo‘yicha' },
    ru: { h: '🇷🇺 <b>Русский</b>', d: ['Сегодня', 'Завтра'], dn: '☀️ День / 🌙 Ночь', rain: n => `🌧 дождь: ${n} обл.`, snow: n => `❄️ снег: ${n} обл.`, dry: '☀️ в основном без осадков', t: kind === '15' ? '🎬 <b>Узбекистан · 15 дней · шаг 3 часа</b>' : '🎬 <b>Ташкент · 72 часа по часам</b> (с 00:00 до 00:00)', avg: 'Среднее — по 14 областям' },
    en: { h: '🇬🇧 <b>English</b>', d: ['Today', 'Tomorrow'], dn: '☀️ Day / 🌙 Night', rain: n => `🌧 rain: ${n} regions`, snow: n => `❄️ snow: ${n} regions`, dry: '☀️ mostly dry', t: kind === '15' ? '🎬 <b>Uzbekistan · 15 days · 3-hour steps</b>' : '🎬 <b>Tashkent · 72 hours, hour by hour</b> (00:00 to 00:00)', avg: 'Average over the 14 regions' } };
  const blk = L => {
    if (L !== 'uz') return T3[L].t;
    const X = T3[L], rows = [0, 1].map(k => {
      const v = (A.adm1 || []).map(a => a.v && a.v[k]).filter(Boolean); if (!v.length || !A.days || !A.days[k]) return null;
      const night = mean(v.filter(x => x[0] != null).map(x => x[0])), day = mean(v.filter(x => x[1] != null).map(x => x[1])), wet = v.filter(x => x[2] >= 60), sn = wet.filter(x => x[3]).length, rn = wet.length - sn;
      const dt = new Date(A.days[k] + 'T12:00:00Z'), wx = !wet.length ? X.dry : [rn ? X.rain(rn) : '', sn ? X.snow(sn) : ''].filter(Boolean).join(' · ');
      return `<b>${X.d[k]}, ${WDF[L][dt.getUTCDay()].toLowerCase()}, ${dt.getUTCDate()} ${MN[L][dt.getUTCMonth()].toLowerCase()}</b>\n${X.dn}: ${sg(day)} / ${sg(night)}${short ? '' : `\n${wx}`}`;
    }).filter(Boolean);
    return `${X.h}\n${X.t}\n<blockquote>${rows.join('\n')}</blockquote>`;
  };
  return `${blk('uz')}\n\n▬▬▬▬▬▬▬▬▬▬\n\n${blk('ru')}\n\n▬▬▬▬▬▬▬▬▬▬\n\n${blk('en')}\n\nℹ️ ECMWF · rasmiy emas / не официальные данные / not official`;
}
async function chanPost72(env, day, kind = '72') {
  const key = `chan_${kind}t_${day}`; if (await kv(env, key)) return;
  const BR = kind === '15' ? ['p15', 'p15_uz.mp4', { width: 1920, height: 1080 }] : ['chan72', 'chan72.mp4', { width: 1080, height: 1920, duration: 52 }];  // 72 h: one video with the three languages inside; 15 days: one video (uz), the post's text in three languages
  const b = await ghApi(env, `branches/${BR[0]}`).then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha, made = b && b.commit && b.commit.commit && Date.parse(b.commit.commit.committer.date);
  if (!sha || !made || new Date(made + TZ * 3600e3).toISOString().slice(0, 10) !== day) return;
  const A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null); if (!A || !A.adm1) return;
  await setKv(env, key, '1');
  const ek = kind === '15' ? 'p15' : 'p72'; await langKeep(env, ek, 'ru', repCaptionBi(A, kind, 'ru')); await langKeep(env, ek, 'en', repCaptionBi(A, kind, 'en'));
  const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: `https://raw.githubusercontent.com/${REPO}/${sha}/${BR[1]}`, supports_streaming: true, ...BR[2], caption: repCaptionBi(A, kind), parse_mode: 'HTML', nosig: true, reply_markup: chanKb(ek) });
  if (!r.ok) { console.log('chan tri', kind, r.description); await setKv(env, key, ''); return; }
  // the regions are in the caption now: no reply under the video
}
// the channel's list (07.12.2026): 07:10 brief · 07:30 mountains (short video) · 08:00 satellite 6 h · 08:30 radar + today by region + buttons · 10:00 Amirsoy ·
// 11:00 today in 14 regions · 12:50 (Sunday) 15 days · 15:00 radar · the whole world · 19:50 world · 20:00 satellite of the day · 20:15 explainer · 20:40 tomorrow · 21:10 fog (only when expected)
async function chanPreview(env) {  // once (07.12.2026): the owner sees in the bot how the new channel posts look
  if (await kv(env, 'chan_prev_1207')) return; const admin = +(await kv(env, 'admin') || 0); if (!admin) return; await setKv(env, 'chan_prev_1207', '1');
  const nl = t => t.replace(/(?:🇺🇿|🇷🇺|🇬🇧)?[ \u00A0]*<b>(?:O‘zbekcha|Русский|English)<\/b>[ \u00A0]*\n?/g, '');
  await tg(env, 'sendMessage', { chat_id: admin, text: '👀 <b>Как будут выглядеть посты канала</b> (пример, в канал не отправлено)', parse_mode: 'HTML' });
  await tg(env, 'sendVideo', { chat_id: admin, video: `${EVRAW}/mtn/mtn_uz.mp4?v=${Math.floor(Date.now() / 3600e3)}`, caption: '07:30 · ' + (MTX.uz || MTX.ru).title, parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080,
    reply_markup: { inline_keyboard: [[{ text: '🤖 Botda ochish · Открыть в боте', url: 'https://t.me/ObHavo_ECMWF_bot?start=map_uz' }]] } }).catch(() => {});
  const info = await radarInfo(env, true);
  if (info) {
    const r = await tg(env, 'sendMediaGroup', { chat_id: admin, media: radarAlbum(info, 'uz') });
    const A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null);
    if (A && A.adm1) await tg(env, 'sendMessage', { chat_id: admin, text: repRegionsBi(A), parse_mode: 'HTML', reply_parameters: r.ok && r.result && r.result[0] ? { message_id: r.result[0].message_id } : undefined,
      reply_markup: { inline_keyboard: [[{ text: '🎬 15 kun · 3 soat · 15 дней', url: 'https://t.me/ObHavo_ECMWF_bot?start=p15_uz' }], [{ text: '📈 Viloyatlar: 7 kun soatma-soat · Области: 7 дней', url: 'https://t.me/ObHavo_ECMWF_bot?start=mg_uz' }]] } });
  }
  const T = { uz: ['', '🛰 <b>Sun’iy yo‘ldoshdan bugun · 07:45–16:30</b>', 'Meteosat tasvirida kun bo‘yi bulutlar qanday harakatlandi — ko‘rinadigan yorug‘lik kanali.'], ru: ['', '🛰 <b>Со спутника сегодня · 07:45–16:30</b>', 'Как за день двигались облака над регионом — снимки Meteosat в видимом свете.'], en: ['', '🛰 <b>From space today · 07:45–16:30</b>', 'How the clouds moved over the region through the day — Meteosat, visible light.'] };
  await tg(env, 'sendMessage', { chat_id: admin, text: '20:00 · ' + ['uz', 'ru', 'en'].map(L => `${T[L][1]}\n${T[L][2]}`).join('\n\n▬▬▬▬▬▬▬▬▬▬\n\n') + '\n\nℹ️ EUMETSAT · Meteosat IODC', parse_mode: 'HTML' });
}
async function chanPreview1209(env) {  // once (09.12.2026): the owner sees the new look of the morning posts in the bot
  if (await kv(env, 'chan_prev_1209')) return; const admin = +(await kv(env, 'admin') || 0); if (!admin) return; await setKv(env, 'chan_prev_1209', '1');
  await tg(env, 'sendMessage', { chat_id: admin, text: '👀 <b>Новый вид постов канала</b> — пример утреннего брифинга (07:10) и гор (07:30). В канал не отправлено.', parse_mode: 'HTML', nosig: true });
  await chanBrief(env, admin).catch(e => console.log('prev brief', e && e.message));
  const M = await mountainsData(env); if (M && M.spots) await tg(env, 'sendVideo', { chat_id: admin, video: `${EVRAW}/mtn/mtn_uz.mp4?v=${Math.floor(Date.now() / 3600e3)}`, caption: mtnCap(M), parse_mode: 'HTML', nosig: true, supports_streaming: true, width: 1920, height: 1080, reply_markup: chanKb('mtn') });
}
async function chanPreview1209b(env) {  // once (09.12.2026, evening): the owner sees the new mountains post and the new radar of Central Asia
  if (await kv(env, 'chan_prev_1209b')) return; const admin = +(await kv(env, 'admin') || 0); if (!admin) return; await setKv(env, 'chan_prev_1209b', '1');
  await tg(env, 'sendMessage', { chat_id: admin, text: '👀 <b>Новый вид: горы (07:30) и радар Центральной Азии (08:30)</b>. В канал не отправлено.', parse_mode: 'HTML', nosig: true });
  const M = await mountainsData(env); if (M && M.spots) await tg(env, 'sendVideo', { chat_id: admin, video: `${EVRAW}/mtn/mtn_uz.mp4?v=${Math.floor(Date.now() / 3600e3)}`, caption: promo(mtnCap(M)), parse_mode: 'HTML', nosig: true, supports_streaming: true, width: 1920, height: 1080, reply_markup: chanKb('mtn') });
  const info = await radarInfo(env, true); if (!info) return;
  const A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null);
  await tg(env, 'sendMediaGroup', { chat_id: admin, nosig: true, media: radarAlbum(info, 'uz').map((x, i) => i ? x : { ...x, caption: promo(radarCaptionCA(info, A)), parse_mode: 'HTML' }) });
}
// once (09.12.2026, evening): today's channel posts are brought to the new look — Uzbek in the post, Russian and English behind the buttons, no separate texts under the videos
const CYR = /[А-Яа-яЁё]/, LAT = /[A-Za-z]/;
const uzOnly = t => noFlags(String(t || '')).split('\n').filter(l => !/^ℹ️|@osmon_obhavo|@ObHavo_ECMWF_bot|^🌐|English$|^(O‘zbekcha|Русский|English)\s*$/.test(l.trim()))
  .filter(l => !(CYR.test(l) && !LAT.test(l))).map(l => CYR.test(l) ? l.split(/ · |; /).filter(x => !CYR.test(x)).join(' · ') : l).join('\n').replace(/▬+/g, '').replace(/\n{3,}/g, '\n\n').trim();
async function fixOne(env, id, m, ctx) {
  const cap = m.caption || '', txt = m.text || '', media = !!(m.video || m.photo || m.animation);
  const A = async () => ctx.A !== undefined ? ctx.A : (ctx.A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null));
  const ed = (c, kb, html = true) => tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: id, caption: c, ...(html ? { parse_mode: 'HTML' } : {}), nosig: true, ...(kb ? { reply_markup: kb } : {}) });
  const res = (w, r) => `${w} ${r && r.ok ? '✓' : (r && r.description) || '—'}`;
  const del = async (w, ids = [id]) => { let ok = 0; for (const x of ids) if ((await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: x })).ok) ok++; return `${w}: удалено ${ok}`; };
  if (!media && /Bugungi signallar|Сигналы на сегодня/.test(txt)) return del('текст сигналов под видео');
  if (!media && /kunduz · день|Kunduz \/ Tun|☀️ kunduz/.test(txt)) return del('список областей под видео');
  if (!media && /Xayrli tong|Доброе утро/.test(txt)) return res('брифинг', await chanBrief(env, CHAN, id));
  if (!cap) return null;
  if (/Радар · 72 часа · Центральная Азия|Радар/.test(cap) && !/Radar ·|Markaziy/.test(cap)) return del('русский альбом радара (дубль)', [id, id + 1]);
  if (/Markaziy Osiyo/.test(cap)) { const info = await radarInfo(env, true); if (!info) return 'радар ЦА: нет данных'; const a = await A(); await keepRadarCA(env, info, a); const e = await ed(radarCaptionCA(info, a, 'uz')); if (!(await kv(env, 'ca_btn_1209'))) { await setKv(env, 'ca_btn_1209', String(id)); await radarBtns(env, id, 'radar'); } return res('радар ЦА', e); }
  if (/Butun dunyo/.test(cap)) { const w = await radarInfoW(env); if (!w) return 'мир: нет данных'; await keepRadarW(env, w); const e = await ed(radarCaption2(w, 'radarw', 'uz')); if (!(await kv(env, 'w_btn_1209'))) { await setKv(env, 'w_btn_1209', String(id)); await radarBtns(env, id, 'radarw'); } return res('радар · мир', e); }
  if (/tog‘lar|Tog‘lar/.test(cap)) { const M = await mountainsData(env); if (!M || !M.spots) return 'горы: нет данных'; await keepMtn(env, M); return res('горы', await ed(mtnCap(M, 'uz'), chanKb('mtn'))); }
  if (/14 viloyat/.test(cap)) { const a = await A(), c = L => [{ uz: '🎬 <b>Bugun kunduzi 14 viloyatda</b>\nSoatma-soat harorat va yog‘in — har bir viloyat uchun.', ru: '🎬 <b>Сегодня днём в 14 областях</b>\nТемпература и осадки по часам — для каждой области.', en: '🎬 <b>Today by day in 14 regions</b>\nHour-by-hour temperature and precipitation — for every region.' }[L], a && a.adm1 ? signalsL(a, 0, L) : ''].filter(Boolean).join('\n\n');
    await langKeep(env, 'short', 'ru', c('ru')); await langKeep(env, 'short', 'en', c('en')); return res('14 областей', await ed(c('uz'), chanKb('short'))); }
  const k = /Amirsoy/.test(cap) ? 'cam' : /Ertangi/.test(cap) ? 'us' : /🌫\s*Tuman/.test(cap) ? 'fog' : /yo‘ldosh|Meteosat|EUMETSAT/.test(cap) ? (/6 soat/.test(cap) ? 'sat6' : 'sat') : /Ertangi/.test(cap) ? 'us' : /Dunyoda/.test(cap) ? 'world' : null;
  if (!k) return null;
  if (!(await kv(env, `post_ru_${k}`))) await langKeep(env, k, 'ru', esc(cap));
  return res(`пост «${k}»`, await ed(uzOnly(cap), chanKb(k), false));
}
async function radarBtnFix1209(env) {  // once: the radars fixed before the button panel came get it now
  if (await kv(env, 'rbtn_fix_1209')) return; const st = JSON.parse((await kv(env, 'fix1209')) || '{}'), log = (st.log || []).join('\n');
  const ca = log.match(/#(\d+) радар ЦА/), w = log.match(/#(\d+) радар · мир/); if (!ca && !w && !st.done) return;
  await setKv(env, 'rbtn_fix_1209', '1');
  if (ca && !(await kv(env, 'ca_btn_1209'))) { const id = +ca[1], info = await radarInfo(env, true), A = await fetch(`${base(env)}/prob/hr/UZ_admin.json?t=${fresh()}`).then(r => r.ok ? r.json() : null).catch(() => null);
    if (info) await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: id, caption: radarCaptionCA(info, A, 'uz'), parse_mode: 'HTML', nosig: true }); await setKv(env, 'ca_btn_1209', String(id)); await radarBtns(env, id, 'radar'); }
  if (w && !(await kv(env, 'w_btn_1209'))) { const id = +w[1], wi = await radarInfoW(env);
    if (wi) await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: id, caption: radarCaption2(wi, 'radarw', 'uz'), parse_mode: 'HTML', nosig: true }); await setKv(env, 'w_btn_1209', String(id)); await radarBtns(env, id, 'radarw'); }
}
async function fixToday1209(env) {
  const K = 'fix1209', st = JSON.parse((await kv(env, K)) || '{}'); if (st.done && st.told) return;
  const admin = +(await kv(env, 'admin') || 0); if (!admin) return;
  if (!st.cur) { const ids = JSON.parse((await kv(env, 'chan_radarw_ids_2026-12-09')) || '[]'); if (!ids.length) return; st.cur = Math.max(...ids) + 12; st.old = 0; st.log = []; }
  const t0 = Date.parse('2026-12-08T19:00:00Z') / 1000, ctx = {};
  for (let n = 0; n < 4 && !st.done; n++) {
    const id = st.cur--; if (id <= 1) { st.done = 1; break; }
    const f = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true }); if (!f.ok) continue;
    await tg(env, 'deleteMessage', { chat_id: admin, message_id: f.result.message_id });
    const m = f.result, od = (m.forward_origin && m.forward_origin.date) || m.forward_date || 0;
    if (od && od < t0) { if (++st.old >= 3) st.done = 1; continue; } st.old = 0;
    try { const r = await fixOne(env, id, m, ctx); if (r) st.log.push(`#${id} ${r}`); } catch (e) { st.log.push(`#${id} ошибка: ${String(e && e.message).slice(0, 80)}`); }
  }
  if (st.done && !st.told) { st.told = 1; await tg(env, 'sendMessage', { chat_id: admin, nosig: true, text: `🛠 Сегодняшние посты канала приведены к новому виду:\n${st.log.join('\n') || '—'}` }); }
  await setKv(env, K, JSON.stringify(st));
}
async function chanFind(env, N, test, back = 25) {  // the channel's posts before N whose text matches (forwarded to the owner and removed there: there is no other way to read a channel)
  const admin = await kv(env, 'admin'); if (!admin) return []; const out = [];
  for (let id = N - 1; id >= N - back; id--) {
    const f = await tg(env, 'forwardMessage', { chat_id: admin, from_chat_id: CHAN, message_id: id, disable_notification: true }); if (!f.ok) continue;
    await tg(env, 'deleteMessage', { chat_id: admin, message_id: f.result.message_id }); const x = f.result, od = (x.forward_origin && x.forward_origin.date) || x.forward_date || 0;
    if (od && od < Date.parse('2026-12-09T19:00:00Z') / 1000) break; if (test(x.caption || x.text || '')) out.push(id);
  }
  return out;
}
async function replace1210(env) {  // once (10.12.2026): today's air and fog posts → the new videos (14 regions) with the new texts; the old posts removed
  const st = JSON.parse((await kv(env, 'repl_1210')) || '{}'); if (st.air && st.fog) return; const log = st.log || [];
  if (!st.air) {
    const ab = await ghApi(env, 'branches/air').then(r => r.ok ? r.json() : null).catch(() => null), sha = ab && ab.commit && ab.commit.sha;
    const ST = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/stations.json`).then(r => r.ok ? r.json() : null).catch(() => null) : null;
    if (ST && ST.regions && Date.parse(ab.commit.commit.committer.date) > Date.parse('2026-12-10T05:20:00Z')) {
      st.air = 1; await setKv(env, 'repl_1210', JSON.stringify(st)); await setKv(env, 'chan_air_2026-12-10', '');
      await chanAir(env, 1000, '2026-12-10'); const N = +((await kv(env, 'chan_air_id_2026-12-10')) || 0);
      if (N) { const old = await chanFind(env, N, t => /Havo sifati/.test(t)); for (const id of old) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id }); log.push(`воздух: новый пост #${N}, удалено ${old.length}`); } else log.push('воздух: новый пост не вышел');
    }
  }
  if (!st.fog) {
    const fb = await ghApi(env, 'branches/fog').then(r => r.ok ? r.json() : null).catch(() => null);
    const F = fb ? await fetch(`${EVRAW}/fog/fog.json?v=${Math.floor(Date.now() / 300e3)}`).then(r => r.ok ? r.json() : null).catch(() => null) : null;
    const sty = fb ? await fetch(`${EVRAW}/fog/style.txt?v=${Math.floor(Date.now() / 300e3)}`).then(r => r.ok ? r.text() : '').catch(() => '') : '';
    if (F && fb.commit && /layers-14/.test(sty)) {  // only the new look (the layers of the legend, 14 regions)
      st.fog = 1; await setKv(env, 'repl_1210', JSON.stringify(st));
      const r = (F.regions || []).length ? await fogChan(env, F, `${EVRAW}/fog/fog24_uz.mp4?v=${Math.floor(Date.now() / 300e3)}`) : null;
      if (r && r.ok) { const N = r.result.message_id, old = await chanFind(env, N, t => /^🌫/.test(t.trim()) || /Tuman ·|Туман ·/.test(t)); for (const id of old) await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id }); log.push(`туман: новый пост #${N}, удалено ${old.length}`); }
      else log.push('туман: сейчас тумана не ожидается — новый пост не нужен, старый оставлен');
    }
  }
  st.log = log; await setKv(env, 'repl_1210', JSON.stringify(st));
  if (st.air && st.fog && !st.told) { st.told = 1; await setKv(env, 'repl_1210', JSON.stringify(st)); const admin = await kv(env, 'admin'); if (admin) await tg(env, 'sendMessage', { chat_id: admin, nosig: true, text: `🔁 Посты канала заменены:\n${log.join('\n')}` }); }
}
async function chanSched(env) {  // once: the channel's rows in notif follow the list
  if (await kv(env, 'chan_sched_1207')) return; await db(env);
  await env.DB.prepare("DELETE FROM notif WHERE chat_id = ?1 AND sec IN ('days', 'cam2', 'c_tash', 'c_r1', 'c_r2', 'air', 'hourly', 'dyn')").bind(CHAN).run();
  await env.DB.prepare("UPDATE notif SET hour = 10 WHERE chat_id = ?1 AND sec = 'cam'").bind(CHAN).run();
  await env.DB.prepare("DELETE FROM notif WHERE chat_id = ?1 AND sec = 'mtn'").bind(CHAN).run();  // the mountains go at 07:30 by chanMtn (notif knows whole hours only)
  await setKv(env, 'chan_sched_1207', todayTZ());
}
async function chanSat6(env, mi, day) {  // 08:00: the satellite's last 6 hours over Uzbekistan
  const key = `chan_sat6_${day}`; if (mi < 480 || mi >= 720 || (await kv(env, key))) return; await setKv(env, key, '1');
  const r = await sendSat(env, CHAN, 'uz', 'UZ', 'clouds').catch(e => ({ ok: false, description: String(e) })); if (r && r.ok === false) console.log('chan sat6', r.description);
}
async function chanMtn(env, mi, day) {  // 07:30: the mountains' short video
  const key = `chan_mtn_${day}`; if (mi < 450 || mi >= 720 || (await kv(env, key))) return; await setKv(env, key, '1');
  await sendMountains(env, CHAN, 'uz').catch(e => console.log('chan mtn', e && e.message));
}
function airChanText(meta, ST, L) {  // the air post: yesterday's official index of Uzhydromet by region, the 72-hour CAMS forecast grouped by category, a short advice
  const X = { uz: { t: '🌬 <b>Havo sifati · 72 soat</b>', obs: d => `🏭 <b>Kecha (${d}) — O‘zgidromet o‘lchovlari</b>`, hi: 'Eng iflos', city: 'Toshkent sh.', lv: ['past', 'ko‘tarilgan', 'yuqori', 'juda yuqori'], lvl: 'daraja', all0: 'Barcha viloyatlarda ifloslanish past ✅',
      fc: '📈 <b>3 kunlik prognoz (CAMS, AQI)</b>', peak: 'eng yuqori', rest: n => `qolgan ${n} viloyat`, cats: ['yaxshi', 'o‘rtacha', 'sezgirlarga zararli', 'zararli', 'juda zararli', 'xavfli'],
      tip: ['Havo toza — sayr va sport uchun yaxshi vaqt.', 'Havo o‘rtacha: sezgir odamlar uzoq vaqt tashqarida qolmagani ma’qul.', 'Bolalar, keksalar va astmasi borlar tashqarida kamroq bo‘lsin, derazalarni yopib turing.', 'Hamma uchun zararli: tashqarida kam bo‘ling, niqob taqing.'], src: 'Manba: O‘zgidromet · CAMS (Copernicus) · Toshkent vaqti' },
    ru: { t: '🌬 <b>Качество воздуха · 72 часа</b>', obs: d => `🏭 <b>Вчера (${d}) — измерения Узгидромета</b>`, hi: 'Грязнее всего', city: 'г. Ташкент', lv: ['низкий', 'повышенный', 'высокий', 'очень высокий'], lvl: 'уровень', all0: 'Во всех областях загрязнение низкое ✅',
      fc: '📈 <b>Прогноз на 3 дня (CAMS, AQI)</b>', peak: 'максимум', rest: n => `остальные ${n} обл.`, cats: ['хорошо', 'умеренно', 'вредно для чувствительных', 'вредно', 'очень вредно', 'опасно'],
      tip: ['Воздух чистый — хорошее время для прогулок и спорта.', 'Воздух умеренный: чувствительным людям лучше не быть долго на улице.', 'Детям, пожилым и астматикам лучше меньше бывать на улице, окна держите закрытыми.', 'Вредно для всех: меньше бывайте на улице, носите маску.'], src: 'Источник: Узгидромет · CAMS (Copernicus) · время ташкентское' },
    en: { t: '🌬 <b>Air quality · 72 hours</b>', obs: d => `🏭 <b>Yesterday (${d}) — Uzhydromet measurements</b>`, hi: 'Most polluted', city: 'Tashkent city', lv: ['low', 'raised', 'high', 'very high'], lvl: 'level', all0: 'Pollution is low in all regions ✅',
      fc: '📈 <b>3-day forecast (CAMS, AQI)</b>', peak: 'peak', rest: n => `the other ${n} regions`, cats: ['good', 'moderate', 'unhealthy for sensitive groups', 'unhealthy', 'very unhealthy', 'hazardous'],
      tip: ['The air is clean — a good time for walks and sport.', 'Moderate air: sensitive people should not stay outside for long.', 'Children, the elderly and people with asthma should limit time outside; keep the windows closed.', 'Unhealthy for everyone: stay inside more, wear a mask.'], src: 'Source: Uzhydromet · CAMS (Copernicus) · Tashkent time' } }[L];
  const DOT = ['🟢', '🟡', '🟠', '🔴', '🟣', '🟤'], nm = t => esc(L === 'ru' ? t.ru : t.uz), f1 = v => L === 'ru' ? v.toFixed(1).replace('.', ',') : v.toFixed(1), cls = v => v < 5 ? 0 : v < 7 ? 1 : v < 14 ? 2 : 3;
  const dm = iso => `${iso.slice(8, 10)}.${iso.slice(5, 7)} ${iso.slice(11, 16)}`, isCity = t => /^(г\. )?Ташкент$/.test(t.ru), out = [X.t];
  const T = ST ? (ST.regions || ST.towns || []).filter(t => t.iza != null) : [];
  if (T.length) { const d = String(meta.obs_date || ''), c = T.find(isCity);
    out.push([X.obs(`${d.slice(8, 10)}.${d.slice(5, 7)}`), `${X.hi}: ${T.slice(0, 3).map(t => `${nm(t)} ${f1(t.iza)}`).join(' · ')}`, ...(c ? [`${X.city}: ${f1(c.iza)} — ${X.lv[cls(c.iza)]} ${X.lvl}`] : []), ...(T[0].iza < 5 ? [X.all0] : [])].join('\n')); }
  const F = meta.fc || [];
  if (F.length) { const by = {}; F.forEach(t => (by[t.cat] = by[t.cat] || []).push(t)); const ks = Object.keys(by).map(Number).sort((a, b) => b - a), lines = [X.fc];
    for (const c of ks) { const g = by[c].sort((a, b) => b.max - a.max), top = g[0];
      lines.push(c === 0 && g.length > 6 && ks.length > 1 ? `${DOT[0]} <b>${X.cats[0]}</b>: ${X.rest(g.length)}` : `${DOT[c]} <b>${X.cats[c]}</b>: ${g.map(nm).join(', ')}${c >= 1 ? ` — ${X.peak} ${top.max} (${nm(top)}, ${dm(top.at)})` : ''}`); }
    out.push(lines.join('\n')); out.push(`💡 ${X.tip[Math.min(3, F[0].cat)]}`); }
  out.push(`<i>${X.src}</i>`); return out.join('\n\n');
}
async function chanAir(env, mi, day) {  // 07:30 the air quality: one video (uz) with the text; Russian (with its video) and English behind the buttons
  const key = `chan_air_${day}`; if (mi < (day === '2026-12-10' ? 510 : 450) || mi > 1260 || (await kv(env, key))) return;  // 10.12: the first one at 08:30
  const ab = await ghApi(env, 'branches/air').then(r => r.ok ? r.json() : null).catch(() => null), sha = ab && ab.commit && ab.commit.sha; if (!sha) return;
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`;
  const meta = await fetch(raw('meta.json')).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!meta || meta.hours !== 72 || Date.now() - Date.parse(meta.made) > 8 * 3600e3) return;  // only the 72-hour video of the last hours
  const ST = await fetch(raw('stations.json')).then(r => r.ok ? r.json() : null).catch(() => null); await setKv(env, key, '1');
  await langKeep(env, 'air', 'ru', airChanText(meta, ST, 'ru'), [raw('aqi_ru.mp4')]); await langKeep(env, 'air', 'en', airChanText(meta, ST, 'en'));
  const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: raw('aqi_uz.mp4'), supports_streaming: true, width: 1920, height: 1080, caption: airChanText(meta, ST, 'uz'), parse_mode: 'HTML', nosig: true, reply_markup: chanKb('air') });
  if (!r.ok) { console.log('chan air', r.description); await setKv(env, key, ''); } else await setKv(env, `chan_air_id_${day}`, String(r.result.message_id));
}
// the decade video (EC46, 14 regions: temperature, precipitation, snow): in the bot under «📅 Prognoz by decades» (🎬 button); NOT in the channel (10.12.2026, the owner)
async function dvidData(env) {
  const b = await ghApi(env, 'branches/dvid').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; if (!sha) return null;
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, J = await fetch(raw('dvid.json')).then(r => r.ok ? r.json() : null).catch(() => null);
  return J && (J.decades || []).length ? { sha, raw, J } : null;
}
function dvidCap(J, L) {
  const MN = { uz: UZMN, ru: RUMN, en: ENMN }, X = { uz: ['📅 <b>O‘n kunlik prognoz · ECMWF</b>', 'O‘zbekiston bo‘yicha o‘rtacha', ['ishonchlilik yuqori', 'ishonchlilik o‘rtacha', 'ishonchlilik past'], 'me’yordan', 'yog‘in', 'qor ehtimoli', 'ECMWF EC46 · me’yor: ERA5-Land 1991–2020'],
    ru: ['📅 <b>Прогноз по декадам · ECMWF</b>', 'в среднем по Узбекистану', ['надёжность высокая', 'надёжность средняя', 'надёжность низкая'], 'к норме', 'осадки', 'вероятность снега', 'ECMWF EC46 · норма: ERA5-Land 1991–2020'],
    en: ['📅 <b>Ten-day outlook · ECMWF</b>', 'Uzbekistan average', ['high reliability', 'medium reliability', 'low reliability'], 'vs normal', 'precipitation', 'chance of snow', 'ECMWF EC46 · normal: ERA5-Land 1991–2020'] };
  const x = X[L] || X.ru, f1 = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1).replace('.', L === 'ru' ? ',' : '.');
  const lab = d => { const s = new Date(d.start + 'T12:00:00Z'), e = new Date(d.end + 'T12:00:00Z'); return L === 'uz' ? `${s.getUTCDate()}–${e.getUTCDate()}-${UZMN[s.getUTCMonth()]}` : `${s.getUTCDate()}–${e.getUTCDate()} ${(MN[L] || RUMN)[s.getUTCMonth()]}`; };
  const blocks = J.decades.map(d => [`🗓 <b>${lab(d)}</b> · ${x[2][d.rel] || ''}`, `🌡 ${x[3]} <b>${f1(d.t_anom)}°</b> · 🌧 ${x[4]} <b>${Math.round(d.p_pct)}%</b>${d.snow_prob != null && d.snow_prob >= 0.3 ? ` · ❄️ ${x[5]} ${Math.round(d.snow_prob * 100)}%` : ''}`, ...(d.comment && d.comment[L] ? [`<i>${esc(String(d.comment[L]).replace(/^.*?(Xulosa|Вывод|Conclusion):\s*/, ''))}</i>`] : [])]);
  return fitCaption(`${x[0]}\n${x[1]}`, blocks, `<i>${x[6]}</i>`);
}
async function dvidSend(env, chat, lang) {  // by URL; if Telegram cannot fetch it, upload the file itself
  const L = ['uz', 'ru', 'en'].includes(lang) ? lang : 'ru', D = await dvidData(env);
  if (!D) return tg(env, 'sendMessage', { chat_id: chat, text: (FDX[L] || FDX.ru).none });
  const cap = dvidCap(D.J, L), url = D.raw(`dvid_${L}.mp4`), kb = { inline_keyboard: [[{ text: (FDX[L] || FDX.ru).btn, callback_data: `FD:${L}` }]] };
  let r = await tg(env, 'sendVideo', { chat_id: chat, video: url, supports_streaming: true, width: 1920, height: 1080, caption: cap, parse_mode: 'HTML', nosig: true, reply_markup: kb });
  if (!r.ok) { console.log('dvid url', r.description); const f = await fetch(url); if (f.ok) { const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', cap); fd.append('parse_mode', 'HTML'); fd.append('supports_streaming', 'true'); fd.append('width', '1920'); fd.append('height', '1080'); fd.append('reply_markup', JSON.stringify(kb)); fd.append('video', new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), `dvid_${L}.mp4`); r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json(); } }
  if (!r.ok) { console.log('dvid upload', r.description); await tg(env, 'sendMessage', { chat_id: chat, text: (FDX[L] || FDX.ru).none }); }
  return r;
}
// 🌍 the globe tour (tools/globe_video.py, branch "globe"): the world → America → Europe → Asia → Uzbekistan → 14 cities with moving icons
async function sendBranchVideo(env, chat, url, cap, kb, name) {
  let r = await tg(env, 'sendVideo', { chat_id: chat, video: url, supports_streaming: true, width: 1920, height: 1080, caption: cap, parse_mode: 'HTML', nosig: true, ...(kb ? { reply_markup: kb } : {}) });
  if (!r.ok) { console.log('video url', name, r.description); const f = await fetch(url); if (f.ok) { const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', cap); fd.append('parse_mode', 'HTML'); fd.append('supports_streaming', 'true'); fd.append('width', '1920'); fd.append('height', '1080'); if (kb) fd.append('reply_markup', JSON.stringify(kb)); fd.append('video', new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), name); r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json(); 
      const id = r.ok && r.result && (r.result.video || r.result.document || {}).file_id; if (id) await setKv(env, await fidKey(url), `${Date.now()}|${id}`).catch(() => {}); } }  // over 20 MB: uploaded once, then sent by file_id
  return r;
}
// 📡 the 7-day radar (docs/radar7-prompt.md, branch "radar7"): ECMWF IFS HRES precipitation + clouds every 3 h — the world, Europe, Asia
const R7A = { ca: { ru: '🇺🇿 Центральная Азия', uz: '🇺🇿 Markaziy Osiyo', en: '🇺🇿 Central Asia' }, world: { ru: '🌍 Весь мир', uz: '🌍 Butun dunyo', en: '🌍 Whole world' }, europe: { ru: '🇪🇺 Европа', uz: '🇪🇺 Yevropa', en: '🇪🇺 Europe' }, asia: { ru: '🌏 Азия', uz: '🌏 Osiyo', en: '🌏 Asia' } };
function r7Menu(env, chat, lang) {
  const L = ['uz', 'ru', 'en'].includes(lang) ? lang : 'ru', t = { ru: '📡 <b>Радар · 7 дней</b>\n7 дней с шагом 3 часа по ECMWF IFS.\n🌧 — осадки и облака, 🌡 — температура. Выберите карту:', uz: '📡 <b>Radar · 7 kun</b>\nECMWF IFS bo‘yicha 7 kun, har 3 soat.\n🌧 — yog‘in va bulutlar, 🌡 — harorat. Xaritani tanlang:', en: '📡 <b>Radar · 7 days</b>\nECMWF IFS precipitation and clouds every 3 hours. Pick a map:' }[L];
  const T7 = { ru: '🌡 Температура', uz: '🌡 Harorat', en: '🌡 Temperature' }[L], P7 = { ru: '🌧 Осадки', uz: '🌧 Yog‘in', en: '🌧 Precipitation' }[L];   // 20.12.2026: a 7-day temperature video for each map too
  const row = (pre, lab) => Object.keys(R7A).map(a => ({ text: `${lab.split(' ')[0]} ${R7A[a][L].replace(/^\S+ /, '')}`, callback_data: `R7:${L}:${pre}${a}` }));
  return tg(env, 'sendMessage', { chat_id: chat, text: t, parse_mode: 'HTML', reply_markup: { inline_keyboard: [row('', P7).slice(0, 2), row('', P7).slice(2), row('t_', T7).slice(0, 2), row('t_', T7).slice(2), navRow(lang, `RH:${lang}`)] } });
}
async function r7Send(env, chat, lang, area) {
  const L = ['uz', 'ru', 'en'].includes(lang) ? lang : 'ru', tmp = String(area).startsWith('t_'); area = String(area).replace(/^t_/, ''); if (!R7A[area]) return r7Menu(env, chat, L);
  const b = await ghApi(env, 'branches/radar7').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const none = { ru: 'Пока не готово — попробуйте чуть позже.', uz: 'Hozircha tayyor emas — birozdan keyin urinib ko‘ring.', en: 'Not ready yet — try again a bit later.' }[L];
  if (!sha) return tg(env, 'sendMessage', { chat_id: chat, text: none });
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, J = await fetch(raw('e7.json')).then(r => r.ok ? r.json() : null).catch(() => null);
  const run = J && J.run ? new Date(J.run) : null, rt = run ? `${String(run.getUTCDate()).padStart(2, '0')}.${String(run.getUTCMonth() + 1).padStart(2, '0')} ${String(run.getUTCHours()).padStart(2, '0')}:00 UTC` : '';
  const head = tmp ? { ru: 'Температура · 7 дней · шаг 3 часа', uz: 'Harorat · 7 kun · har 3 soat', en: 'Temperature · 7 days · every 3 h' }[L] : { ru: 'Осадки и облака · 7 дней · шаг 3 часа', uz: 'Yog‘in va bulutlar · 7 kun · har 3 soat', en: 'Precipitation and clouds · 7 days · every 3 h' }[L];
  const cap = `📡 <b>${R7A[area][L]} · ${head}</b>\n<i>ECMWF IFS HRES 0.25° · ${rt}</i>`;
  const kb = { inline_keyboard: [[{ text: { ru: '📡 Другие карты', uz: '📡 Boshqa xaritalar', en: '📡 Other maps' }[L], callback_data: `R7:${L}:menu` }]] };
  const r = await sendBranchVideo(env, chat, raw(`${area}/radar_${tmp ? 'temp' : 'precip'}_${L}.mp4`), cap, kb, `radar7_${tmp ? 't' : 'p'}_${area}_${L}.mp4`);
  if (!r.ok) await tg(env, 'sendMessage', { chat_id: chat, text: none });
  return r;
}
async function udSend(env, chat, lang) {  // 20.12.2026: Uzbekistan · 3 days with the camera moving (tools/tv_dyn.py, branch uzdyn)
  const L = lang === 'uz' ? 'uz' : 'ru', b = await ghApi(env, 'branches/uzdyn').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const X = { uz: ['🇺🇿 <b>O‘zbekiston · 3 kun</b>\nG‘arb, markaz, Toshkent va vodiy: kunduz va tun, asosiy voqea, 3 kunlik xulosa. ECMWF IFS, har 3 soat.', 'Hozircha tayyor emas — birozdan keyin urinib ko‘ring.'],
    ru: ['🇺🇿 <b>Узбекистан · 3 дня</b>\nЗапад, центр, Ташкент и долина: день и ночь, главное событие, итог на 3 дня. ECMWF IFS, шаг 3 часа.', 'Пока не готово — попробуйте чуть позже.'] }[L];
  if (!sha) return tg(env, 'sendMessage', { chat_id: chat, text: X[1] });
  const r = await sendBranchVideo(env, chat, `https://raw.githubusercontent.com/${REPO}/${sha}/dyn_${L}.mp4`, X[0], { inline_keyboard: [] }, `uzdyn_${L}.mp4`);
  if (!r.ok) await tg(env, 'sendMessage', { chat_id: chat, text: X[1] }); return r;
}
async function globeSend(env, chat, lang, vert = false) {   // 21.12.2026: three films (+ cyclones and anticyclones with comments), horizontal or vertical  // docs/globe2-prompt.md: two videos — 1) clouds · precipitation · thunderstorms, 2) temperature · wind
  const L = lang === 'uz' ? 'uz' : 'ru', b = await ghApi(env, 'branches/world7').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
  const X = { uz: ['🌍 <b>Dunyo · 7 kun</b>', ['1/3 · 🌀 Siklonlar va antisiklonlar · izohlar bilan', '2/3 · ☁️ Bulutlar · 🌧 yog‘in va qor · ⚡ momaqaldiroq', '3/3 · 🌡 Harorat · 💨 shamol'], 'Dunyo, Amerika, Yevropa va Osiyo — har 3 soatda, 7 kun: siklon va antisiklonlar, yog‘in, harorat.', 'Hozircha tayyor emas — birozdan keyin urinib ko‘ring.'],
    ru: ['🌍 <b>Мир · 7 дней</b>', ['1/3 · 🌀 Циклоны и антициклоны · с комментариями', '2/3 · ☁️ Облака · 🌧 осадки и снег · ⚡ грозы', '3/3 · 🌡 Температура · 💨 ветер'], 'Мир, Америка, Европа и Азия — каждые 3 часа, 7 дней: циклоны и антициклоны, осадки, температура.', 'Пока не готово — попробуйте чуть позже.'] }[L];
  if (!sha) return tg(env, 'sendMessage', { chat_id: chat, text: X[3] });
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, J = await fetch(raw('e7.json')).then(r => r.ok ? r.json() : null).catch(() => null);
  const run = J && J.run ? new Date(J.run) : null, rl = run ? `<i>ECMWF IFS HRES 0.25° · ${String(run.getUTCDate()).padStart(2, '0')}.${String(run.getUTCMonth() + 1).padStart(2, '0')} ${String(run.getUTCHours()).padStart(2, '0')}:00 UTC</i>` : '';
  let r = { ok: false };
  const V = vert ? 'world_v' : 'world', PR = ['pr', 'wx', 'tw'];
  for (const [i, p] of PR.entries()) {
    const kb = i === PR.length - 1 ? { inline_keyboard: [[{ text: L === 'uz' ? '🇷🇺 Русский' : '🇺🇿 O‘zbekcha', callback_data: `GB:${L === 'uz' ? 'ru' : 'uz'}` }]] } : null;   // 21.12.2026: one horizontal film
    const cap = [X[0], `<b>${X[1][i]}</b>`, i === 0 ? X[2] : '', rl].filter(Boolean).join('\n');
    const r1 = await sendBranchVideo(env, chat, raw(`${V}_${p}_${L}.mp4`), cap, kb, `world7_${vert ? 'v_' : ''}${p}_${L}.mp4`); r = r1.ok ? r1 : r;
  }
  if (!r.ok) await tg(env, 'sendMessage', { chat_id: chat, text: X[3] });
  return r;
}
async function globeAdminOnce(env, mi) {  // the newest globe version to the owner once (14.12.2026: the schematic two-video version)
  if (mi < 420 || (await kv(env, 'globe_admin_once8'))) return;
  const admin = await kv(env, 'admin'); if (!admin) return;
  const b = await ghApi(env, 'branches/globe').then(r => r.ok ? r.json() : null).catch(() => null); if (!b || !b.commit) return;
  const J = await fetch(`https://raw.githubusercontent.com/${REPO}/${b.commit.sha}/e7.json`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!J || !J.built || J.built < '2026-12-17T20:00') return;
  await setKv(env, 'globe_admin_once8', 'sending');
  const r = await globeSend(env, admin, 'ru').catch(e => ({ ok: false, description: e && e.message }));
  await setKv(env, 'globe_admin_once8', r && r.ok ? 'done' : '');
}
async function chanDvid(env, mi) {  // ONE preview to the owner (10.12.2026), then only on request through the button
  if (mi < 420 || (await kv(env, 'dvid_admin_once2'))) return;  // once2: 10.12 22:19 the first preview did not reach the owner
  const admin = await kv(env, 'admin'); if (!admin) return;
  await setKv(env, 'dvid_admin_once2', 'sending');
  const r = await dvidSend(env, admin, 'uz').catch(e => ({ ok: false, description: e && e.message }));
  await setKv(env, 'dvid_admin_once2', r && r.ok ? 'done' : '');
}
// ❄️ «Qor qachon?» — the chance of snow for the 14 regions for 15 days from the 51 ECMWF ensemble members (what Uzhydromet does not publish: one forecast, not a probability).
// In the channel Mon and Thu 17:00 and once on 11.12.2026 (the owner: «публикуй интересный пост»); ru / en behind the buttons
const SN14 = [['Toshkent sh.', 'г. Ташкент', 'Tashkent city', 41.31, 69.28], ['Toshkent vil.', 'Ташкентская обл.', 'Tashkent reg.', 41.0, 69.9], ['Sirdaryo', 'Сырдарья', 'Syrdarya', 40.49, 68.78],
  ['Jizzax', 'Джизак', 'Jizzakh', 40.12, 67.84], ['Samarqand', 'Самарканд', 'Samarkand', 39.65, 66.96], ['Farg‘ona', 'Фергана', 'Fergana', 40.38, 71.79], ['Namangan', 'Наманган', 'Namangan', 41.0, 71.67],
  ['Andijon', 'Андижан', 'Andijan', 40.78, 72.34], ['Qashqadaryo', 'Кашкадарья', 'Kashkadarya', 38.86, 65.79], ['Surxondaryo', 'Сурхандарья', 'Surkhandarya', 37.22, 67.28], ['Buxoro', 'Бухара', 'Bukhara', 39.77, 64.42],
  ['Navoiy', 'Навои', 'Navoi', 40.1, 65.38], ['Xorazm', 'Хорезм', 'Khorezm', 41.55, 60.63], ['Qoraqalpog‘iston', 'Каракалпакстан', 'Karakalpakstan', 42.46, 59.61]];
async function snow15Data() {
  const q = `latitude=${SN14.map(r => r[3]).join(',')}&longitude=${SN14.map(r => r[4]).join(',')}&daily=snowfall_sum,temperature_2m_min&models=ecmwf_ifs025&forecast_days=15&timezone=Asia%2FTashkent`;
  const j = await fetch(`https://ensemble-api.open-meteo.com/v1/ensemble?${q}`, { signal: AbortSignal.timeout(20000) }).then(r => r.ok ? r.json() : null).catch(() => null);
  const A = Array.isArray(j) ? j : j ? [j] : []; if (A.length !== SN14.length) return null;
  return A.map((o, i) => { const d = o.daily || {}, ks = Object.keys(d).filter(k => /^snowfall_sum(_member\d+)?$/.test(k)), kt = Object.keys(d).filter(k => /^temperature_2m_min(_member\d+)?$/.test(k));
    if (ks.length < 20) return null;
    const days = (d.time || []).map((t, n) => { const v = ks.map(k => d[k][n]).filter(x => x != null), tm = kt.map(k => d[k][n]).filter(x => x != null).sort((a, b) => a - b);
      return { t, p: v.length ? v.filter(x => x >= 1).length / v.length : 0, tmin: tm.length ? tm[Math.floor(tm.length / 2)] : null }; });
    return { r: SN14[i], days, n: ks.length };
  });
}
function snow15Text(D, L, ny) {
  const li = { uz: 0, ru: 1, en: 2 }[L], MN = { uz: UZMN, ru: RUMN, en: ENMN }[L], dl = t => { const x = new Date(t + 'T12:00:00Z'); return L === 'uz' ? `${x.getUTCDate()}-${MN[x.getUTCMonth()].slice(0, 3)}` : `${x.getUTCDate()} ${MN[x.getUTCMonth()].slice(0, 3)}`; };
  const X = { uz: ['❄️ <b>Qor qachon yog‘adi?</b> · 15 kunlik ehtimol', 'ECMWF ansambli: {n} ta variantning nechtasida 1 sm dan ortiq qor', 'Eng katta ehtimol', 'kun ≥30%', 'Qor kutilmaydi', '🗓 <b>Toshkent sh. kunlar bo‘yicha</b>', '🎄 <b>Yangi yil-chi?</b>', '31-dekabr hali 15 kundan uzoqda. ECMWF EC46 oylik prognozi: 21–31-dekabr o‘n kunligida O‘zbekiston bo‘yicha o‘rtacha qor ehtimoli <b>{p}%</b>. Har dushanba va payshanba yangilaymiz.', 'Bitta prognoz emas — {n} ta model variantidan ehtimol. Shu sababli bu sonlar «yog‘adi / yog‘maydi»dan aniqroq.'],
    ru: ['❄️ <b>Когда пойдёт снег?</b> · вероятность на 15 дней', 'Ансамбль ECMWF: доля вариантов (из {n}) с более чем 1 см снега за день', 'Максимум', 'дн. ≥30%', 'Снега не ожидается', '🗓 <b>г. Ташкент по дням</b>', '🎄 <b>А Новый год?</b>', 'До 31 декабря больше 15 дней. Месячный прогноз ECMWF EC46: вероятность снега в декаду 21–31 декабря в среднем по Узбекистану <b>{p}%</b>. Обновляем по понедельникам и четвергам.', 'Не один прогноз, а вероятность по {n} вариантам модели — поэтому эти цифры честнее, чем «будет / не будет».'],
    en: ['❄️ <b>When will it snow?</b> · 15-day chance', 'ECMWF ensemble: how many of {n} runs give more than 1 cm of snow', 'Peak', 'days ≥30%', 'No snow expected', '🗓 <b>Tashkent city day by day</b>', '🎄 <b>And New Year?</b>', 'Dec 31 is still more than 15 days away. ECMWF EC46 monthly outlook: chance of snow for Dec 21–31, Uzbekistan average, is <b>{p}%</b>. Updated every Monday and Thursday.', 'Not one forecast but a probability from {n} model runs — more honest than a plain “yes / no”.'] }[L];
  const n = D[0].n, rows = D.map(x => { const top = x.days.reduce((a, b) => b.p > a.p ? b : a), k = x.days.filter(d => d.p >= 0.3).length; return { x, top, k }; }).sort((a, b) => b.top.p - a.top.p || b.k - a.k);
  const ic = p => p >= 0.6 ? '🔵' : p >= 0.3 ? '🟣' : p >= 0.1 ? '⚪️' : '▫️';
  const lines = rows.map(({ x, top, k }) => top.p < 0.1 ? `▫️ ${esc(x.r[li])} — ${X[4]}` : `${ic(top.p)} <b>${esc(x.r[li])}</b> — ${dl(top.t)} <b>${Math.round(top.p * 100)}%</b>${k ? ` · ${k} ${X[3]}` : ''}`);
  const T = D[0].days.filter(d => d.p >= 0.1).slice(0, 8).map(d => `${dl(d.t)} ${Math.round(d.p * 100)}%${d.tmin != null ? ` (${d.tmin > 0.5 ? '+' : d.tmin < -0.5 ? '−' : ''}${Math.abs(Math.round(d.tmin))}°)` : ''}`);
  const out = [X[0], `<i>${X[1].replace('{n}', n)}</i>`, '', ...lines];
  if (T.length) out.push('', X[5], T.join(' · '));
  if (ny != null) out.push('', X[6], X[7].replace('{p}', Math.round(ny * 100)));
  out.push('', `<i>${X[8].replace('{n}', n)}</i>`);
  return out.join('\n');
}
async function chanSnow15(env, force) {
  const D = await snow15Data(); if (!D || D.some(x => !x)) { console.log('snow15: no data'); return { ok: false, description: 'no data' }; }
  const dv = await dvidData(env).catch(() => null), dec = dv && dv.J.decades.find(d => d.start <= '2026-12-31' && d.end >= '2026-12-31'), ny = dec && dec.snow_prob != null ? dec.snow_prob : null;
  for (const L of ['ru', 'en']) await langKeep(env, 'snow15', L, snow15Text(D, L, ny));
  return tg(env, 'sendMessage', { chat_id: CHAN, text: snow15Text(D, 'uz', ny), parse_mode: 'HTML', nosig: true, disable_web_page_preview: true, reply_markup: chanKb('snow15') });
}
async function snow15Tick(env, mi, day) {
  const wd = new Date(day + 'T12:00:00Z').getUTCDay(), once = day === '2026-12-11' && mi >= 930;
  if (!once && !((wd === 1 || wd === 4) && mi >= 1020 && mi < 1200)) return;
  const key = `chan_snow15_${day}`; if (await kv(env, key)) return; await setKv(env, key, '1');
  const r = await chanSnow15(env).catch(e => ({ ok: false, description: e && e.message }));
  if (!r || !r.ok) { console.log('snow15', r && r.description); const a = await kv(env, 'admin'); if (a) await tg(env, 'sendMessage', { chat_id: a, text: `❄️ snow15: ${r && r.description}` }); }
}
async function chanShort2(env, mi, day) {  // 20.12.2026 (the owner): «Bugun viloyatlarda» (9:16, extra_videos.py short) twice a day: 07:40 the day, 18:40 the night
  const slot = mi >= 1120 ? 'pm' : mi >= 460 ? 'am' : null; if (!slot || (slot === 'am' && mi > 700)) return;
  const key = `chan_short2_${day}_${slot}`; if (await kv(env, key)) return;
  const b = await ghApi(env, 'branches/extra').then(r => r.ok ? r.json() : null).catch(() => null); if (!b) return;
  const built = new Date(Date.parse(b.commit.commit.committer.date) + TZ * 3600e3), bh = built.getUTCHours();   // a fresh build of this half of the day
  if (built.toISOString().slice(0, 10) !== day || (slot === 'pm' ? bh < 16 : bh >= 12)) { if (mi > (slot === 'pm' ? 1260 : 660)) await setKv(env, key, 'stale'); return; }
  await setKv(env, key, '1'); const r = await sendExtra(env, CHAN, 'uz', 'short', true);
  if (!r || !r.ok) { console.log('chanShort2', r && r.description); await setKv(env, key, ''); }
}
async function chanMtn3d(env, mi, day) {  // 20.12.2026 (the owner): every day at 09:30 the mountains in 3D (tools/mtn3d.py, branch mtn3d) and the text for skiers and walkers
  const key = `chan_mtn3d_${day}`; if (mi < 570 || mi > 900 || (await kv(env, key))) return;
  const b = await ghApi(env, 'branches/mtn3d').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha; if (!sha) return;
  const made = new Date(Date.parse(b.commit.commit.committer.date) + TZ * 3600e3).toISOString().slice(0, 10); if (made !== day) { if (mi > 840) await setKv(env, key, 'stale'); return; }
  const raw = f => `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, txt = await fetch(raw('mtn3d_uz.txt')).then(r => r.ok ? r.text() : '').catch(() => ''); if (!txt) return;
  await setKv(env, key, '1');
  const cap = `🏔 <b>Tog‘larda ob-havo · 3 kun</b>\nO‘zbekiston, Qirg‘iziston va Qozog‘iston tog‘lari 3D ko‘rinishda: pastki va yuqori stansiyalarda harorat, qor, shamol — har 3 soatda (ECMWF).\nKim uchun qaysi kun qulay — pastda 👇`;
  const r = await sendBranchVideo(env, CHAN, raw('mtn3d_uz.mp4'), cap, { inline_keyboard: [[{ text: '🤖 Joyingiz uchun prognoz · @ObHavo_ECMWF_bot', url: 'https://t.me/ObHavo_ECMWF_bot' }]] }, `mtn3d_${day}_uz.mp4`);
  if (!r || !r.ok) { await setKv(env, key, ''); return; }
  const parts = []; let cur = ''; for (const ln of txt.split('\n')) { if ((cur + ln).length > 3800) { parts.push(cur); cur = ''; } cur += ln + '\n'; } if (cur.trim()) parts.push(cur);
  for (const p of parts) await tg(env, 'sendMessage', { chat_id: CHAN, text: p, parse_mode: 'HTML', disable_web_page_preview: true, reply_to_message_id: r.result && r.result.message_id });
}
async function chanTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), day = now.toISOString().slice(0, 10); if (now.getUTCHours() < 7) return;
  const mi = now.getUTCHours() * 60 + now.getUTCMinutes();
  await chanDvid(env, mi).catch(e => console.log('chanDvid', e && e.message));
  await snow15Tick(env, mi, day).catch(e => console.log('snow15', e && e.message));
  await chanMtn3d(env, mi, day).catch(e => console.log('mtn3d', e && e.message));
  await globeAdminOnce(env, mi).catch(e => console.log('globe', e && e.message));
  // 18.12.2026 (the owner): no separate 07:30 air and mountain posts; they are buttons under the 07:10 morning post (BRIEF_KB)
  await chanSched(env);
  await chanPreview1209b(env).catch(e => console.log('prev', e && e.message));
  // the satellite posts (chanSat6, chanSat) are off: 18.12.2026, the owner «спутника убери и с канала тоже»
  // ustoryOwner (the story videos for the owner) is off: not needed (09.12.2026)
  await ustoryDel(env);  // 20.12.2026 (the owner): the districts video is no longer posted to the channel; the last one is removed
  await chanRadar(env, now, day).catch(e => console.log('chanRadar', e && e.message));
  // 20.12.2026: no 15:00 world radar — the world goes once, at 19:50, as «The world · 7 days»
  if (now.getUTCDay() === 0 && mi >= 770) await chanPost72(env, day, '15');  // Sunday 12:50: Uzbekistan · 15 days, 3-hour step (no other day)
}
// every evening: the day's satellite film (Meteosat IODC, visible light over the daylight hours) — one post, one video, three languages (tools/sat_fox.py, branch satfox)
async function chanSat(env, now, day) {
  const key = `chan_sat_${day}`; if (now.getUTCHours() * 60 + now.getUTCMinutes() < 1200 || (await kv(env, key))) return;
  const b = await ghApi(env, 'branches/satfox').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha, made = b && b.commit && b.commit.commit && Date.parse(b.commit.commit.committer.date);
  if (!sha || !made || new Date(made + TZ * 3600e3).toISOString().slice(0, 10) !== day || new Date(made + TZ * 3600e3).getUTCHours() < 16) return;
  const meta = await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/sat.json`).then(r => r.ok ? r.json() : null).catch(() => null); if (!meta) return;
  await setKv(env, key, '1');
  const hm = iso => new Date(Date.parse(iso) + TZ * 3600e3).toISOString().slice(11, 16), a = hm(meta.first), z = hm(meta.last), v = meta.vis;
  const T = { uz: ['🇺🇿 <b>O‘zbekcha</b>', `🛰 <b>Sun’iy yo‘ldoshdan bugun · ${a}–${z}</b>`, v ? 'Meteosat tasvirida kun bo‘yi bulutlar qanday harakatlandi — ko‘rinadigan yorug‘lik kanali.' : 'Meteosat tasvirida bulutlar harakati — infraqizil kanal (oq — sovuq, baland bulut).'],
    ru: ['🇷🇺 <b>Русский</b>', `🛰 <b>Со спутника сегодня · ${a}–${z}</b>`, v ? 'Как за день двигались облака над регионом — снимки Meteosat в видимом свете.' : 'Как двигались облака — Meteosat, инфракрасный канал (белое — холодные высокие облака).'],
    en: ['🇬🇧 <b>English</b>', `🛰 <b>From space today · ${a}–${z}</b>`, v ? 'How the clouds moved over the region through the day — Meteosat, visible light.' : 'How the clouds moved — Meteosat, infrared (white = cold, high cloud).'] };
  const vid = `https://raw.githubusercontent.com/${REPO}/${sha}/sat.mp4`; for (const L of ['ru', 'en']) await langKeep(env, 'sat', L, `${T[L][1]}\n${T[L][2]}\n\n<i>EUMETSAT · Meteosat IODC</i>`, [vid]);
  const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: vid, supports_streaming: true, width: 1920, height: 1080, duration: meta.duration || 12, nosig: true, reply_markup: chanKb('sat'),
    caption: `${T.uz[1]}\n${T.uz[2]}\n\n<i>EUMETSAT · Meteosat IODC</i>`, parse_mode: 'HTML' });
  if (!r.ok) { console.log('chan sat', r.description); await setKv(env, key, ''); }
}
// every evening from 18:00: the hazard story for tomorrow (ice / fog by region; three vertical videos, one album); no post when none is expected (tools/hazard_story.py, branch hazard)
async function chanHazard(env, now, day) {
  const key = `chan_hz_${day}`; if (now.getUTCHours() < 18 || (await kv(env, key))) return;
  const b = await ghApi(env, 'branches/hazard').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha, made = b && b.commit && b.commit.commit && Date.parse(b.commit.commit.committer.date);
  if (!sha || !made || new Date(made + TZ * 3600e3).toISOString().slice(0, 10) !== day || new Date(made + TZ * 3600e3).getUTCHours() < 17) return;
  const meta = await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/hz.json`).then(r => r.ok ? r.json() : null).catch(() => null); if (!meta) return;
  await setKv(env, key, '1'); if (meta.none) return;
  const T = { uz: ['🇺🇿', '⚠️ <b>Ertaga xavfli hodisalar</b>', 'Yaxmalak', 'Tuman'], ru: ['🇷🇺', '⚠️ <b>Завтра: опасные явления</b>', 'Гололедица', 'Туман'], en: ['🇬🇧', '⚠️ <b>Tomorrow: hazards</b>', 'Black ice', 'Fog'] };
  const blk = L => [`${T[L][0]} ${T[L][1]}`, meta.ice && meta.ice[L] && meta.ice[L].length ? `🧊 <b>${T[L][2]}:</b> ${esc(meta.ice[L].join(', '))}` : '', meta.fog && meta.fog[L] && meta.fog[L].length ? `🌫 <b>${T[L][3]}:</b> ${esc(meta.fog[L].join(', '))}` : ''].filter(Boolean).join('\n');
  const media = ['uz', 'ru', 'en'].map((L, i) => ({ type: 'video', media: `https://raw.githubusercontent.com/${REPO}/${sha}/hz_${L}.mp4`, width: 1080, height: 1920, duration: meta.duration || 5, supports_streaming: true, ...(i ? {} : { caption: `${blk('uz')}\n\n▬▬▬▬▬▬▬▬▬▬\n\n${blk('ru')}\n\n▬▬▬▬▬▬▬▬▬▬\n\n${blk('en')}\n\nℹ️ ECMWF · Open-Meteo`.slice(0, 1000), parse_mode: 'HTML' }) }));
  const r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media });
  if (!r.ok) { console.log('chan hazard', r.description); await setKv(env, key, ''); }
}
// every night from 03:00: the places asked for at least twice in the last 7 days are built ahead, so in the morning they go out at once;
// the video is sent silently to the admin to get Telegram's file id, then that message is deleted
async function prebuildTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), h = now.getUTCHours(); if (h < 3 || h >= 5) return;
  const admin = await kv(env, 'admin'); if (!admin) return;
  const day = now.toISOString().slice(0, 10), done = +(await kv(env, `pre_${day}`) || 0); if (done >= 30) return;
  await env.DB.exec('CREATE TABLE IF NOT EXISTS pvq (day TEXT, lat REAL, lon REAL, lang TEXT, n INTEGER, PRIMARY KEY (day, lat, lon, lang))');
  const since = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
  const top = (await env.DB.prepare('SELECT lat, lon, lang, SUM(n) AS n FROM pvq WHERE day >= ?1 GROUP BY lat, lon, lang HAVING SUM(n) >= 2 ORDER BY SUM(n) DESC LIMIT 30').bind(since).all()).results || [];
  const pend = JSON.parse((await kv(env, 'pv_pend')) || '[]').filter(x => Date.now() - x.t < 90 * 60e3);
  let k = done;
  for (let n = 0; n < 4 && k < top.length; k++) {
    const q = top[k];
    if (await pvCached(env, q.lat, q.lon, q.lang)) continue;  // already made in the last 12 hours
    const p = await nearestPlace(env, q.lat, q.lon, 25), wi = await whereIs(env, q.lat, q.lon, q.lang).catch(() => null);
    const name = wi ? wi.short : p ? pname(p, q.lang) : `${q.lat.toFixed(2)}, ${q.lon.toFixed(2)}`, iso = p ? p[4] : (wi && wi.cc) || '', tag = `pre${k}`;
    const r = await ghApi(env, 'actions/workflows/place15.yml/dispatches', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ ref: 'main', inputs: { lat: String(q.lat), lon: String(q.lon), name, iso, lang: q.lang, chat: tag, only: 'place' } }) });
    if (!r.ok) break;
    pend.push({ c: tag, to: String(admin), store: 1, l: q.lang, lat: q.lat, lon: q.lon, L2: q.lang, n: name, f: `${wi ? wi.full : name} · ${q.lat.toFixed(2)}, ${q.lon.toFixed(2)}`, t: Date.now(), k: ['place'] }); n++;
  }
  await setKv(env, 'pv_pend', JSON.stringify(pend)); await setKv(env, `pre_${day}`, String(k));
}
async function pvTick(env) {  // each video is pushed by its own job to od-<chat>-<kind>; the job then pokes /pv, so it goes out at once (the cron is the fallback)
  const pend = JSON.parse((await kv(env, 'pv_pend')) || '[]'); if (!pend.length) return;
  const keep = [];
  for (const x of pend) {
    const X = PVX[x.l] || PVX.ru, left = [];
    if (x.h7) {  // the 72-hour video of a place: its own progress, sending and failure
      const H = H7X[x.l] || H7X.ru, b = await ghApi(env, `branches/od-${x.c}-h72`).then(r => r.ok ? r.json() : null).catch(() => null);
      const sha = b && b.commit && b.commit.sha, when = b && Date.parse(b.commit.commit.committer.date), age = Date.now() - x.t;
      if (sha && when >= x.t) {
        const ins = await env.DB.prepare('INSERT OR IGNORE INTO meta (k, v) VALUES (?1, ?2)').bind(`pvs_${x.c}_${sha}`, String(Date.now())).run();
        if (!ins.meta || !ins.meta.changes) continue;
        const u = `https://raw.githubusercontent.com/${REPO}/${sha}/h72.mp4`;
        if (x.mid) for (const n of ['3', '2', '1']) { await tg(env, 'editMessageText', { chat_id: x.c, message_id: x.mid, text: `🎬 ${n}…` }).catch(() => {}); await new Promise(r => setTimeout(r, 900)); }
        await tg(env, 'sendChatAction', { chat_id: x.c, action: 'upload_video' });
        const r = await tg(env, 'sendVideo', { chat_id: x.c, video: u, supports_streaming: true, width: 1080, height: 1920, duration: 39, caption: H.cap.replace('{n}', x.n), reply_markup: { inline_keyboard: [[{ text: H.dl, url: u }]] } });
        if (x.mid) await tg(env, 'deleteMessage', { chat_id: x.c, message_id: x.mid });
        if (!r.ok) { console.log('h72 send', r.description); await tg(env, 'sendMessage', { chat_id: x.c, text: H.fail, reply_markup: { inline_keyboard: [[{ text: H.retry, callback_data: h7Cb(x.l, x.lat, x.lon) }]] } }); }
        continue;
      }
      if (age > 12 * 60e3) {  // it did not come: say so, with a retry button
        const body = { chat_id: x.c, text: H.fail, reply_markup: { inline_keyboard: [[{ text: H.retry, callback_data: h7Cb(x.l, x.lat, x.lon) }]] } };
        if (x.mid) { const e = await tg(env, 'editMessageText', { ...body, message_id: x.mid }); if (!e.ok) await tg(env, 'sendMessage', body); } else await tg(env, 'sendMessage', body);
        continue;
      }
      if (x.mid && Date.now() - (x.pt || 0) > 20e3) {  // the progress bar: by time, it takes about 4 minutes
        x.pt = Date.now(); await tg(env, 'editMessageText', { chat_id: x.c, message_id: x.mid, text: `${H.prog.replace('{n}', x.n)}\n${h7Bar(Math.min(95, 3 + age / 2400))}` }).catch(() => {});
      }
      keep.push(x); continue;
    }
    if (x.mid && Date.now() - (x.pt || 0) > 20e3 && !x.cd) {  // the progress bar: by time, it takes about 5 minutes
      x.pt = Date.now(); await tg(env, 'editMessageText', { chat_id: x.c, message_id: x.mid, text: `${X.wait.replace('{n}', x.n)}\n${h7Bar(Math.min(95, 3 + (Date.now() - x.t) / 3300))}` }).catch(() => {});
    }
    for (const k of (x.k || ['country', 'place'])) {
      const b = await ghApi(env, `branches/od-${x.c}-${k}`).then(r => r.ok ? r.json() : null).catch(() => null);
      const sha = b && b.commit && b.commit.sha, when = b && Date.parse(b.commit.commit.committer.date);
      if (!sha || when < x.t) { left.push(k); continue; }
      const lock = `pvs_${x.c}_${sha}`;  // two pokes at once must not send it twice
      const ins = await env.DB.prepare('INSERT OR IGNORE INTO meta (k, v) VALUES (?1, ?2)').bind(lock, String(Date.now())).run();
      if (!ins.meta || !ins.meta.changes) continue;
      if (x.mid && !x.cd) {  // the first finished video: 3 … 2 … 1, then it goes out
        x.cd = 1;
        for (const n of ['3', '2', '1']) { await tg(env, 'editMessageText', { chat_id: x.c, message_id: x.mid, text: `🎬 ${n}…` }).catch(() => {}); await new Promise(r => setTimeout(r, 900)); }
        await tg(env, 'deleteMessage', { chat_id: x.c, message_id: x.mid }).catch(() => {});
      }
      const tree = await ghApi(env, `git/trees/${sha}`).then(r => r.ok ? r.json() : null).catch(() => null);
      for (const f of ((tree && tree.tree) || []).map(f => f.path).filter(f => f.endsWith('.mp4'))) {
        const r = await tg(env, 'sendVideo', { chat_id: x.to || x.c, disable_notification: !!x.store, video: `https://raw.githubusercontent.com/${REPO}/${sha}/${f}`, supports_streaming: true, width: 1920, height: 1080,
          caption: (f.startsWith('place') ? X.capP.replace('{n}', x.n) + (x.f ? `\n🗺 ${x.f}` : '') : X.capC.replace('{n}', x.cn || x.n)) });
        if (!r.ok) console.log('pv send', x.c, f, r.description);
        else if (f.startsWith('place') && x.lat != null && r.result && r.result.video) {  // kept for the next request nearby
          await env.DB.exec('CREATE TABLE IF NOT EXISTS pvc (id INTEGER PRIMARY KEY AUTOINCREMENT, lat REAL, lon REAL, lang TEXT, fid TEXT, n TEXT, f TEXT, t INTEGER)');
          await env.DB.prepare('INSERT INTO pvc (lat, lon, lang, fid, n, f, t) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)').bind(x.lat, x.lon, x.L2 || 'ru', r.result.video.file_id, x.n, x.f || '', Date.now()).run();
          await env.DB.prepare('DELETE FROM pvc WHERE t < ?1').bind(Date.now() - 3 * 864e5).run();
        }
        if (x.store && r.ok) await tg(env, 'deleteMessage', { chat_id: x.to, message_id: r.result.message_id });
      }
    }
    if (left.length && Date.now() - x.t < 45 * 60e3) { keep.push({ ...x, k: left }); continue; }
    if (left.length && x.mid && !x.cd) await tg(env, 'deleteMessage', { chat_id: x.c, message_id: x.mid }).catch(() => {});
    if (left.length && !x.to) await tg(env, 'sendMessage', { chat_id: x.c, text: X.late });
    await setKv(env, `pv_${x.c}`, '0');
  }
  await setKv(env, 'pv_pend', JSON.stringify(keep));
  await env.DB.prepare("DELETE FROM meta WHERE k LIKE 'pvs_%' AND CAST(v AS INTEGER) < ?1").bind(Date.now() - 864e5).run();
}
// the data stopped updating (the GitHub workflow failed): tell the bot's admin, at most every 12 hours
// every morning at 09:00 (Tashkent): how many people used the bot and the site
// the bot's profile: how many people use it, in the short description (Telegram's own subtitle under the name cannot be changed); refreshed every 3 hours; and the count in the bot's name, so it shows in the chat header
async function subsDesc(env, force = false) {
  if (!env.DB) return; await db(env);
  const slot = String(Math.floor(Date.now() / (3 * 3600e3)));
  if (!force && (await kv(env, 'sdesc_slot2')) === slot) return;
  await setKv(env, 'sdesc_slot2', slot);
  const n = ((await env.DB.prepare('SELECT COUNT(*) AS n FROM users').first()) || {}).n || 0, k = String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  const r = await tg(env, 'setMyShortDescription', { short_description: `👥 ${k} obunachi · подписчиков\nOb-havo · Погода — 15 kun, 10 model (ECMWF, NOAA, DWD, UKMO, CMC). Kanal: @osmon_obhavo`.slice(0, 120) });
  if (!r.ok && !/not modified/i.test(r.description || '')) console.log('short description', r.description);
  // the name in the chat header: rounded (6,2K), changed only when the rounded number changes (Telegram limits name changes)
  const kk = n >= 1000 ? `${(Math.floor(n / 100) / 10).toFixed(1).replace('.', ',').replace(',0', '')}K` : String(n), name = `Osmon ☁️ Ob-havo · 👥 ${kk}`;
  if ((await kv(env, 'bot_name')) !== name) {
    const q = await tg(env, 'setMyName', { name });
    if (q.ok) await setKv(env, 'bot_name', name); else console.log('bot name', q.description);
  }
}
async function statsTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3); if (now.getUTCHours() < 9) return;
  const day = now.toISOString().slice(0, 10), admin = await kv(env, 'admin');
  if (!admin || (await kv(env, 'stats_day')) === day) return;
  await setKv(env, 'stats_day', day);
  const since = new Date(Date.now() - 864e5).toISOString(), one = async (q, ...a) => (await env.DB.prepare(q).bind(...a).first()) || {};
  const tot = await one('SELECT COUNT(*) AS n FROM users'), act = await one('SELECT COUNT(*) AS n FROM users WHERE seen > ?1', since), neu = await one('SELECT COUNT(*) AS n FROM users WHERE first > ?1', since);
  const grp = await one("SELECT COUNT(*) AS n FROM subs WHERE type <> 'private'"), prv = await one("SELECT COUNT(*) AS n FROM subs WHERE type = 'private'");
  const langs = (await env.DB.prepare('SELECT lang, COUNT(*) AS n FROM users WHERE seen > ?1 GROUP BY lang ORDER BY n DESC').bind(since).all()).results;
  let site = '';
  try { const y = new Date(Date.now() - 864e5).toISOString().slice(0, 10); const h = await one('SELECT COALESCE(SUM(n),0) AS n FROM hits WHERE day = ?1', y); site = `\n🌐 Сайт за вчера: ${h.n}`; } catch (e) { /* no visits table yet */ }
  try { const S = await searchStats(env, 1); if (S.tot) site += `\n🔎 Поиск: ${S.tot} — ${S.top.slice(0, 5).map(x => `${esc(x.q)} ${x.n}`).join(', ')}${S.miss.length ? ` · не нашлось: ${S.miss.slice(0, 3).map(x => esc(x.q)).join(', ')}` : ''}`; } catch (e) { /* no searches yet */ }
  try { const V = await (await fetch(`${base(env)}/prob/verify/index.json`)).json(); const o = V.uz || V.overall; if (o) site += `\n🎯 Точность (30 дн.): осадки ${o.rain}%, температура ±${o.t_mae}°`; } catch (e) { /* not yet */ }
  await tg(env, 'sendMessage', { chat_id: admin, text: `📊 <b>Бот за сутки</b> (${day})\n👤 Заходили: <b>${act.n}</b>\n🆕 Новых: <b>${neu.n}</b>\n👥 Всего пользователей: ${tot.n}\n💬 Групп и каналов: ${grp.n}\n🔔 Личных подписок: ${prv.n}\n🗣 Языки: ${langs.map(x => `${x.lang || '?'} ${x.n}`).join(', ') || '—'}${site}\n\n/users — список`, parse_mode: 'HTML' });
}
// GitHub often skips scheduled runs: the worker starts the site build itself every 3 hours (needs the GH_TOKEN secret)
// a copy of the bot's database (users, subscriptions, settings) sent to the admin as a file every night at 03:00
async function backupTick(env) {
  if (!env.DB) return;
  const now = new Date(Date.now() + TZ * 3600e3); if (now.getUTCHours() < 3) return;
  const day = now.toISOString().slice(0, 10), admin = await kv(env, 'admin');
  if (!admin || (await kv(env, 'backup_day')) === day) return;
  await setKv(env, 'backup_day', day);
  const dump = {};
  for (const t of ['users', 'subs', 'meta']) { try { dump[t] = (await env.DB.prepare(`SELECT * FROM ${t}`).all()).results; } catch (e) { dump[t] = []; } }
  dump.meta = dump.meta.filter(r => !/^(guide|alert_|build_at)/.test(r.k));
  const fd = new FormData();
  fd.append('chat_id', admin); fd.append('caption', `💾 Резервная копия базы бота · ${day}\nПользователей: ${dump.users.length}, подписок: ${dump.subs.length}`);
  fd.append('disable_notification', 'true');
  fd.append('document', new Blob([JSON.stringify(dump, null, 1)], { type: 'application/json' }), `osmon_backup_${day}.json`);
  await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd });
}
// the second safety net for the site builds (the first is the hourly knock in .github/workflows/update.yml): this worker's
// own cron, which never skips, looks at when the live site was built (site/build.json). Over 3.5 h old and no build
// running → it starts a new build itself (needs the GH_TOKEN secret: a GitHub token with Actions read & write for this
// repository) and tells the admin; when the fresh data is on the site, it says so too.
const REPO = 'otabekvafoev92-del/ob-havo-ecmwf';
const GH_MEMO = new Map();  // the branch heads (videos, forecasts) asked on many button presses: one GitHub call a minute per branch, not one per press
async function ghApi(env, path, init = {}) {
  if (!init.method && /^branches\/[^/?]+$/.test(path)) { const m = GH_MEMO.get(path);
    if (m && Date.now() - m.t < 60e3) return new Response(m.b, { status: m.s, headers: { 'content-type': 'application/json' } });
    const r = await ghFetch(env, path, init), b = await r.text(); if (r.status === 200 || r.status === 404) GH_MEMO.set(path, { t: Date.now(), b, s: r.status }); return new Response(b, { status: r.status, headers: { 'content-type': 'application/json' } }); }
  return ghFetch(env, path, init);
}
function ghFetch(env, path, init = {}) {
  return fetch(`https://api.github.com/repos/${REPO}/${path}`, { ...init, headers: { 'user-agent': 'osmon-bot', accept: 'application/vnd.github+json',
    ...(env.GH_TOKEN ? { authorization: `Bearer ${env.GH_TOKEN}` } : {}), ...(init.headers || {}) } });
}
// a newer complete forecast run (00/12 UTC: ECMWF ENS, AIFS ENS and GEFS all to 15 days) than the one on the site
async function newRunReady(env, model) {
  const now = Date.now(), H = 3600e3;
  let r = Math.floor(now / (12 * H)) * 12 * H; if (now - r < 7.4 * H) r -= 12 * H;  // they are complete ~7.5 h after the run
  if (model && Date.parse(model) >= r) return false;
  const k = new Date(r).toISOString(), d = k.slice(0, 10).replace(/-/g, ''), h = k.slice(11, 13);
  if ((await kv(env, 'run_seen')) === k) return true;
  const urls = [`https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/${d}/${h}z/ifs/0p25/enfo/${d}${h}0000-360h-enfo-ef.index`,
    `https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/${d}/${h}z/aifs-ens/0p25/enfo/${d}${h}0000-360h-enfo-pf.index`,
    `https://noaa-gefs-pds.s3.amazonaws.com/gefs.${d}/${h}/atmos/pgrb2ap5/gep30.t${h}z.pgrb2a.0p50.f360.idx`];
  for (const u of urls) if (!(await fetch(u, { method: 'HEAD' }).then(x => x.ok).catch(() => false))) return false;
  await setKv(env, 'run_seen', k); return true;
}
// the bot's own check-up: every 2 hours (the :00 run) the data that the posts need are checked; a fault → a warning to the owner at once (once per fault per 6 h) and the build is restarted;
// at 00:00, 06:00, 12:00 and 18:00 Tashkent a short technical briefing is sent even when all is well
const HEALTH = [  // [key, name, branch (or 'site' / 'run:<job>'), max age in hours, the workflow that rebuilds it]
  ['site', 'Основной прогноз ECMWF (сайт, бот)', 'site', 14, 'update.yml'], ['radar', 'Радар · Центральная Азия (08:30)', 'radar', 26, 'radar.yml'], ['radarw', 'Радар · весь мир (15:00)', 'radarw', 26, 'radar.yml'],
  ['fog', 'Туман (21:10)', 'fog', 9, 'fog.yml'], ['cam', 'Камера Амирсой (10:00)', 'cam', 8, 'cam.yml'],
  ['ustory', 'Погода на завтра (20:40)', 'ustory', 26, 'ustory.yml'], ['explain', 'Познавательное видео (20:15)', 'explain', 30, 'explain.yml'], ['extra', 'Утренние и вечерние картинки', 'extra', 14, 'extra.yml'],
  ['mgram', 'Метеограммы областей', 'mgram', 26, 'meteogram.yml'], ['chan', 'Выпуск постов канала (бот)', 'run:chan', 1, null], ['notif', 'Утренний брифинг и туман (бот)', 'run:chanNotif', 1, null]];
async function healthTick(env) {
  const now = new Date(Date.now() + TZ * 3600e3), hr = now.getUTCHours(), mi = now.getUTCMinutes(); if (mi >= 20 || hr % 2) return;
  const slot = `${now.toISOString().slice(0, 10)}T${String(hr).padStart(2, '0')}`; if ((await kv(env, 'health_slot')) === slot) return; await setKv(env, 'health_slot', slot);
  const admin = +(await kv(env, 'admin') || 0); if (!admin) return; await db(env);
  const ok = [], bad = [], acts = [];
  for (const [k, name, src, maxH, wf] of HEALTH) {
    let at = null, why = '';
    try {
      if (src === 'site') { const B = await fetch(`${base(env)}/build.json?t=${Date.now()}`).then(r => r.ok ? r.json() : null).catch(() => null); at = B && B.built ? Date.parse(B.built) : null; }
      else if (src.startsWith('run:')) { const v = await kv(env, 'run_last_' + src.slice(4)); if (v) { const [t, st] = [v.slice(0, 8), v.slice(9)]; at = Date.parse(`${new Date().toISOString().slice(0, 10)}T${t}Z`); if (at > Date.now()) at -= 86400e3; if (st && st !== 'ok') why = st; } }
      else { const b = await ghApi(env, `branches/${src}`).then(r => r.ok ? r.json() : null).catch(() => null); at = b && b.commit ? Date.parse(b.commit.commit.committer.date) : null; }
    } catch (e) { why = String(e && e.message || e).slice(0, 80); }
    const age = at ? (Date.now() - at) / 3600e3 : null, late = age == null || age > maxH || !!why;
    const when = at ? new Date(at + TZ * 3600e3).toISOString().slice(5, 16).replace('T', ' ').replace(/^(\d\d)-(\d\d)/, '$2.$1') : '—';
    if (!late) { ok.push(`✅ ${name} — ${when}`); await setKv(env, 'health_bad_' + k, ''); continue; }
    const cause = why ? `ошибка: ${why}` : age == null ? 'нет данных о сборке' : `не обновлялось ${age.toFixed(1)} ч (норма до ${maxH} ч) — расписание GitHub пропустило запуск или сборка упала`;
    let act = 'нужна проверка вручную';
    if (wf) {
      const lastKick = +(await kv(env, 'health_kick_' + k) || 0);
      if (Date.now() - lastKick > 3 * 3600e3) { const r = await ghApi(env, `actions/workflows/${wf}/dispatches`, { method: 'POST', body: JSON.stringify({ ref: 'main' }), headers: { 'content-type': 'application/json' } }).catch(() => null);
        await setKv(env, 'health_kick_' + k, String(Date.now())); act = r && (r.ok || r.status === 204) ? `сборка ${wf} перезапущена автоматически` : `перезапуск ${wf} не удался`; }
      else act = 'сборка уже перезапущена, ждём результат';
    } else if (src.startsWith('run:')) act = 'бот перезапустит задачу в следующем цикле (каждые 20 мин); если повторится — проверю бюджет запуска';
    bad.push({ k, line: `⚠️ <b>${name}</b> — последнее обновление ${when}\n   причина: ${cause}\n   меры: ${act}` });
  }
  // 21.12.2026 (the owner): the code check (check.yml, every push): a script that does not compile is a warning at once (it would break its nightly build)
  { const J = await ghApi(env, 'actions/workflows/check.yml/runs?branch=main&per_page=1').then(r => r.ok ? r.json() : null).catch(() => null), run = J && J.workflow_runs && J.workflow_runs[0];
    if (run && run.status === 'completed') { const when = new Date(Date.parse(run.updated_at) + TZ * 3600e3).toISOString().slice(5, 16).replace('T', ' ').replace(/^(\d\d)-(\d\d)/, '$2.$1');
      if (run.conclusion === 'failure') bad.push({ k: 'check_' + run.head_sha.slice(0, 7), line: `⚠️ <b>Проверка кода</b> — ошибка в коммите ${run.head_sha.slice(0, 7)} (${when})\n   причина: скрипт или workflow не проходит проверку синтаксиса\n   меры: ${run.html_url}` });
      else ok.push(`✅ Проверка кода — ${when}`); } }
  // the cloud archive (Google Drive + OneDrive): free space, files that did not upload, why
  let arch = '';
  { const b = await ghApi(env, 'branches/archive-status').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
    const A = sha ? await fetch(`https://raw.githubusercontent.com/${REPO}/${sha}/status.json`).then(r => r.ok ? r.json() : null).catch(() => null) : null;
    const gb = x => (x / 1073741824).toFixed(1), sp = (n, d) => !d ? `${n}: нет ответа` : d.error ? `${n}: ошибка (${String(d.error).slice(0, 60)})` : `${n}: свободно ${gb(d.free || 0)} из ${gb(d.total || 0)} ГБ`;
    if (!A) arch = '☁️ Облачный архив: ещё не запускался';
    else if (!A.configured) arch = '☁️ Облачный архив: диски не подключены (нет секрета RCLONE_CONF)';
    else {
      const age = (Date.now() - Date.parse(A.at)) / 3600e3, when = new Date(Date.parse(A.at) + TZ * 3600e3).toISOString().slice(5, 16).replace('T', ' ').replace(/^(\d\d)-(\d\d)/, '$2.$1');
      arch = [`☁️ <b>Облачный архив</b> — последняя выгрузка ${when}${age > 14 ? ' ⚠️ опоздала' : ''}`, `   ${sp('Google Drive', A.gdrive)}`, `   ${sp('OneDrive', A.onedrive)}`,
        A.failed && A.failed.length ? `   ⚠️ не загрузилось: ${A.failed.join(', ')}${A.log_tail ? `\n   причина: ${esc(A.log_tail.split('\n').filter(l => /ERROR|error|quota|403|429|token/i.test(l)).slice(-2).join(' / ').slice(0, 300) || 'см. журнал сборки archive.yml')}` : ''}` : '   все файлы загружены и проверены по контрольным суммам'].join('\n');
      if ((A.failed && A.failed.length) || age > 14) bad.push({ k: 'archive', line: `⚠️ <b>Облачный архив</b>\n${arch.split('\n').slice(1).join('\n')}` });
      else ok.push('✅ Облачный архив — ' + when);
    } }
  const fresh = []; for (const b of bad) { const was = +(await kv(env, 'health_bad_' + b.k) || 0); if (Date.now() - was > 6 * 3600e3) { fresh.push(b); await setKv(env, 'health_bad_' + b.k, String(Date.now())); } }
  const brief = hr % 6 === 0, stamp = `${now.toISOString().slice(8, 10)}.${now.toISOString().slice(5, 7)} ${String(hr).padStart(2, '0')}:00`;
  if (brief) {
    const txt = [`🩺 <b>Техбрифинг · ${stamp}</b>`, '', bad.length ? `<b>Не обновилось / опоздало (${bad.length}):</b>\n${bad.map(b => b.line).join('\n')}` : '<b>Все данные обновлены вовремя, ошибок не обнаружено.</b>', '',
      `<b>Обновилось вовремя (${ok.length}):</b>\n<blockquote expandable>${ok.join('\n')}</blockquote>`, '', arch, '', `Состояние системы: ${bad.length ? (bad.length > 3 ? '🔴 серьёзные сбои' : '🟡 есть отставания, меры приняты') : '🟢 норма'}`].join('\n');
    await tg(env, 'sendMessage', { chat_id: admin, text: txt.slice(0, 4000), parse_mode: 'HTML', nosig: true });
  } else if (fresh.length) await tg(env, 'sendMessage', { chat_id: admin, text: `🚨 <b>Предупреждение · ${stamp}</b>\n\n${fresh.map(b => b.line).join('\n\n')}`.slice(0, 4000), parse_mode: 'HTML', nosig: true });
}
async function staleTick(env) {
  const admin = await kv(env, 'admin');
  const B = await fetch(`${base(env)}/build.json?t=${Date.now()}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!B || !B.built) return;  // the stamp comes with the first build after this change
  const built = Date.parse(B.built), age = (Date.now() - built) / 3600e3;
  const kicked = +(await kv(env, 'kick_at') || 0);
  // a build we started has reached the site: good news, once
  if (kicked && built > kicked) {
    await setKv(env, 'kick_at', '');
    if (admin && (await kv(env, 'kick_why')) === 'stale') await tg(env, 'sendMessage', { chat_id: admin, text: `✅ Данные обновлены после перезапуска: сайт собран ${tkt(B.built)} по Ташкенту.` });
    return;
  }
  // ECMWF runs twice a day (00 and 12 UTC, complete ~7.5 h later): the site is rebuilt when a NEW run is ready; between two runs the same data simply grow older (up to ~12 h), that is normal.
  // A rebuild of the same run is only a safety net when no new build came for 13 h.
  if (age < 13 && !(await newRunReady(env, B.model))) return;
  if (kicked && Date.now() - kicked < 100 * 60e3) return;  // a build we started is still on its way (they take 40–80 min)
  const runs = await ghApi(env, 'actions/workflows/update.yml/runs?per_page=5').then(r => r.ok ? r.json() : null).catch(() => null);
  const busy = runs && (runs.workflow_runs || []).find(r => r.status === 'in_progress' || r.status === 'queued' || r.status === 'pending' || r.status === 'waiting');
  if (busy) {  // GitHub is building already: only worry when it hangs
    const mins = (Date.now() - Date.parse(busy.run_started_at || busy.created_at)) / 60e3;
    if (mins > 150 && admin && Date.now() - +(await kv(env, 'hang_at') || 0) > 6 * 3600e3) {
      await setKv(env, 'hang_at', String(Date.now()));
      await tg(env, 'sendMessage', { chat_id: admin, text: `⚠️ Сборка сайта идёт уже ${Math.round(mins)} мин (обычно 40–80). Посмотреть: ${busy.html_url}`, disable_web_page_preview: true });
    }
    return;
  }
  const last = runs && (runs.workflow_runs || [])[0], why = last && last.conclusion && last.conclusion !== 'success' ? ` Последняя сборка: ${last.conclusion}.` : '';
  if (env.GH_TOKEN) {
    const r = await ghApi(env, 'actions/workflows/update.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main' }), headers: { 'content-type': 'application/json' } });
    await setKv(env, 'kick_at', String(Date.now())); await setKv(env, 'kick_why', age >= 13 ? 'stale' : 'run');
    if (admin && (age >= 13 || r.status !== 204)) await tg(env, 'sendMessage', { chat_id: admin, text: r.status === 204  // a routine new-run build: no message
      ? `🔄 Обновление было пропущено: данным на сайте ${Math.round(age)} ч.${why} Запустил новую сборку сам — данные будут примерно через 45 мин, я напишу.`
      : `⚠️ Данным ${Math.round(age)} ч, но запустить сборку не удалось (GitHub ответил ${r.status}). Проверьте токен GH_TOKEN в Cloudflare.` });
    return;
  }
  // no token: tell the admin how to fix it (at most twice a day)
  if (admin && Date.now() - +(await kv(env, 'stale_at') || 0) > 12 * 3600e3) {
    await setKv(env, 'stale_at', String(Date.now()));
    await tg(env, 'sendMessage', { chat_id: admin, text: `⚠️ Данные сайта и бота не обновлялись ${Math.round(age)} ч.${why}\nЧтобы я сам перезапускал пропущенные сборки, добавьте в Cloudflare секрет GH_TOKEN (токен GitHub с правом Actions: Read and write).` });
  }
}
// the point-forecast streams (ECMWF IFS HRES 0.1°: wind, precip, clouds, temp → streams/): GitHub's own schedule does not fire in this repository, so the
// worker starts the four stream workflows every 2.5 h; each one looks for a new ECMWF run and does nothing when there is none
async function ptTick(env) {
  if (!env.GH_TOKEN) return;
  const last = +(await kv(env, 'pt_kick') || 0); if (Date.now() - last < 2.5 * 3600e3) return;
  await setKv(env, 'pt_kick', String(Date.now()));
  for (const w of ['pt-wind', 'pt-precip', 'pt-clouds', 'pt-temp']) {
    const r = await ghApi(env, `actions/workflows/${w}.yml/dispatches`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ref: 'main' }) });
    console.log('pt start', w, r.status);
  }
}
const WDF = { uz: ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba'], ru: ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота'], en: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] };
const dayLabel = (d, lang) => { const dt = new Date(d + 'T12:00:00Z'); return `${(WDF[lang] || WDF.ru)[dt.getUTCDay()]}, ${String(dt.getUTCDate()).padStart(2, '0')}.${String(dt.getUTCMonth() + 1).padStart(2, '0')}`; };
const localToday = off => new Date(Date.now() + (off || 0) * 3600e3).toISOString().slice(0, 10);
function forecastText(item, lang, name, id, opt = {}) {
  const days = Object.entries((item && item.days) || {}).filter(([d]) => d >= localToday(item && item.off));
  if (!days.length) return null;
  const city = item.city ? `${item.city}: ` : '';
  const strip = t => (city && t.startsWith(city) ? t.slice(city.length) : t);
  const out = [`${FLAG[id] || '🌍'} <b>${esc(name)}</b>${item.city ? ` · ${esc(item.city)}` : ''}`];
  if (opt.updated) out.push(`<i>${T[lang].upd}: ${opt.updated}</i>`);
  out.push('');
  const [d0, d1] = days;
  out.push(`${icon(d0[1])} <b>${T[lang].tdy}, ${dayLabel(d0[0], lang)}</b>\n${esc(strip(d0[1]))}`);
  if (d1) out.push(`\n${icon(d1[1])} <b>${T[lang].tmw}, ${dayLabel(d1[0], lang)}</b>\n${esc(strip(d1[1]))}`);
  const rest = days.slice(2, 2 + (opt.more ?? 5));
  if (rest.length) {
    out.push(`\n📆 <b>${T[lang].next}</b>`);
    out.push(`<blockquote>${rest.map(([d, t]) => `${icon(t)} <b>${dayLabel(d, lang)}</b> — ${esc(strip(t).replace(/\.\s.*$/, '.'))}`).join('\n')}</blockquote>`);
  }
  let s = out.join('\n');
  if (opt.foot) s += `\n\n${opt.foot}`;
  // Telegram counts the visible characters (tags excluded): drop later days until the caption fits
  const visible = x => x.replace(/<[^>]+>/g, '').replace(/&(amp|lt|gt);/g, '_').length;
  if (opt.limit && visible(s) > opt.limit) return (opt.more ?? 5) > 0 ? forecastText(item, lang, name, id, { ...opt, more: (opt.more ?? 5) - 1 }) : s.slice(0, opt.limit);
  return s;
}
function allDays(item, lang) {
  return Object.entries((item && item.days) || {}).filter(([d]) => d >= localToday(item && item.off)).map(([d, t]) => `${icon(t)} <b>${dayLabel(d, lang)}</b> — ${esc(t)}`).join('\n');
}

/* ---------- updates ---------- */
// ECMWF phone videos (branch ev, every 3 h): the stations over the last 6 hours, then the forecast for 12 hours or 3 days with the clouds moving
const EVRAW = 'https://raw.githubusercontent.com/otabekvafoev92-del/ob-havo-ecmwf';
const EVT = {
  ru: { t: '🎬 <b>Видео-прогноз ECMWF</b>\nТучи и осадки в движении: сначала факт метеостанций за 6 часов, затем прогноз.', b12: '🎬 12 часов', b3: '🎬 3 дня', bobs: '📡 Факт: метеостанции', byest: '📅 Как было вчера (метеостанции)', pyest: '📅 Выберите область — покажу, что было по метеостанциям вчера и сегодня:', bplace: '📍 Мой город, регион, район или посёлок', pplace: '📍 Что показать?', bcity: '🏙 Город', bregion: '🗺 Регион (область)', bdist: '📍 Район', bvil: '🏘 Посёлок / кишлак', pcity: '🏙 Выберите город:', pdreg: '📍 Сначала область:', pdist: '📍 Район:', pvil: '🏘 Напишите название посёлка после /v — например:\n<code>/v Чимган</code>\nИли отправьте 📎 геолокацию — покажу погоду в этой точке.', nf: 'Не нашёл «{q}» в Узбекистане. Попробуйте иначе написать или отправьте геолокацию.', fnow: 'сейчас', fnight: 'до {t}° к ночи', fday: 'до {t}° днём', frain: '🌧 дождь {a}–{b} ч, до {mm} мм', fsnow: '🌨 снег {a}–{b} ч, до {mm} мм', fdry: '☀️ без осадков 12 ч', ffog: '🌫 туман {a}–{b} ч', fin: 'в районе {d}', b7: '🗓 По дням: 7 дней', c7: '🗓 <b>Погода по дням: 7 дней</b>', breg: '📍 Моя область крупно', preg: '📍 Выберите область — покажу её целиком, с районами:', creg: '📍 <b>{r}</b> · прогноз на 12 часов',
        c12: '🌦 <b>Погода: 6 часов факт + 12 часов прогноз</b>', c3: '🌦 <b>Погода: 6 часов факт + 3 дня прогноз</b>', cobs: '📡 <b>Что показали метеостанции Узбекистана</b>',
        run: 'Прогон ECMWF {r} UTC · обновлено {m} по Ташкенту', wet: 'Больше всего осадков: {t} — {mm} мм', dry: 'Заметных осадков не ожидается', err: 'Видео сейчас обновляется, попробуйте через пару минут.' },
  uz: { t: '🎬 <b>ECMWF video-prognozi</b>\nBulutlar va yog‘in harakatda: avval 6 soatlik meteostansiyalar fakti, keyin prognoz.', b12: '🎬 12 soat', b3: '🎬 3 kun', bobs: '📡 Fakt: meteostansiyalar', byest: '📅 Kecha qanday bo‘ldi (meteostansiyalar)', pyest: '📅 Viloyatni tanlang — meteostansiyalar kecha va bugun nima ko‘rsatganini aytaman:', bplace: '📍 Shahrim, viloyat, tuman yoki qishloq', pplace: '📍 Nimani ko‘rsatay?', bcity: '🏙 Shahar', bregion: '🗺 Viloyat', bdist: '📍 Tuman', bvil: '🏘 Qishloq / posyolok', pcity: '🏙 Shaharni tanlang:', pdreg: '📍 Avval viloyat:', pdist: '📍 Tuman:', pvil: '🏘 Qishloq nomini /v dan keyin yozing — masalan:\n<code>/v Chimyon</code>\nYoki 📎 geolokatsiya yuboring — shu nuqtadagi ob-havoni ko‘rsataman.', nf: '«{q}» O‘zbekistonda topilmadi. Boshqacha yozib ko‘ring yoki geolokatsiya yuboring.', fnow: 'hozir', fnight: 'tunga {t}° gacha', fday: 'kunduzi {t}° gacha', frain: '🌧 yomg‘ir {a}–{b}, {mm} mm gacha', fsnow: '🌨 qor {a}–{b}, {mm} mm gacha', fdry: '☀️ 12 soat yog‘insiz', ffog: '🌫 tuman {a}–{b}', fin: '{d} tumanida', b7: '🗓 Kunlar bo‘yicha: 7 kun', c7: '🗓 <b>Kunlar bo‘yicha ob-havo: 7 kun</b>', breg: '📍 Viloyatim yaqindan', preg: '📍 Viloyatni tanlang — tumanlari bilan butunligicha ko‘rsataman:', creg: '📍 <b>{r}</b> · 12 soatlik prognoz',
        c12: '🌦 <b>Ob-havo: 6 soat fakt + 12 soat prognoz</b>', c3: '🌦 <b>Ob-havo: 6 soat fakt + 3 kun prognoz</b>', cobs: '📡 <b>O‘zbekiston meteostansiyalari nimani ko‘rsatdi</b>',
        run: 'ECMWF hisobi {r} UTC · Toshkent vaqti {m} da yangilandi', wet: 'Eng ko‘p yog‘in: {t} — {mm} mm', dry: 'Sezilarli yog‘in kutilmaydi', err: 'Video hozir yangilanmoqda, bir necha daqiqadan so‘ng urinib ko‘ring.' } };
const evKb = L => ({ inline_keyboard: [[{ text: EVT[L].b12, callback_data: `EV:${L}:12h` }, { text: EVT[L].b3, callback_data: `EV:${L}:3d` }], [{ text: EVT[L].b7, callback_data: `EV:${L}:7d` }], [{ text: EVT[L].bplace, callback_data: `EV:${L}:place` }], [{ text: EVT[L].byest, callback_data: `EV:${L}:yest` }], [{ text: EVT[L].bobs, callback_data: `EV:${L}:obs` }]] });
const EVREG = [[13, 'Ташкент', 'Toshkent sh.'], [8, 'Ташкентская', 'Toshkent vil.'], [7, 'Самаркандская', 'Samarqand'], [11, 'Бухарская', 'Buxoro'], [12, 'Кашкадарьинская', 'Qashqadaryo'],
  [6, 'Сурхандарьинская', 'Surxondaryo'], [5, 'Навоийская', 'Navoiy'], [10, 'Джизакская', 'Jizzax'], [9, 'Сырдарьинская', 'Sirdaryo'], [2, 'Ферганская', 'Farg‘ona'],
  [0, 'Андижанская', 'Andijon'], [1, 'Наманганская', 'Namangan'], [4, 'Хорезмская', 'Xorazm'], [3, 'Каракалпакстан', 'Qoraqalpog‘iston']];
const two = btns => btns.reduce((rows, b, i) => { if (i % 2 === 0) rows.push([]); rows[rows.length - 1].push(b); return rows; }, []);
const evRegKb = (L, p = 'r') => ({ inline_keyboard: two(EVREG.map(r => ({ text: L === 'uz' ? r[2] : r[1], callback_data: `EV:${L}:${p}${r[0]}` }))) });
// what the weather stations reported yesterday and today (obs branch, stations_days.json), with what it meant for going out
const EVY = {
  ru: { title: '📅 <b>{r}</b> · по метеостанциям', d0: 'Вчера', d1: 'Сегодня (до {h})', imp: ['🟢 благоприятно', '🟡 так себе', '🔴 неблагоприятно'],
        why: { fog_morning: 'утренний туман', fog: 'туман', snow: 'снег', rain_heavy: 'сильный дождь', rain: 'дождь', thunder: 'гроза', dust: 'пыль', frost: 'мороз', cold: 'холодно', heat: 'сильная жара', hot: 'жарко', storm: 'шторм', wind: 'сильный ветер' },
        none: 'Нет свежих сводок станций этой области.', fogw: '🌫 туман {h} (видимость от {v} км)', pr: '💧 {mm} мм', wind: '💨 до {w} м/с', src: 'Источник: сводки SYNOP метеостанций (ВМО), каждые 3 часа.' },
  uz: { title: '📅 <b>{r}</b> · meteostansiyalar bo‘yicha', d0: 'Kecha', d1: 'Bugun ({h} gacha)', imp: ['🟢 qulay', '🟡 o‘rtacha', '🔴 noqulay'],
        why: { fog_morning: 'ertalabki tuman', fog: 'tuman', snow: 'qor', rain_heavy: 'kuchli yomg‘ir', rain: 'yomg‘ir', thunder: 'momaqaldiroq', dust: 'chang', frost: 'sovuq', cold: 'salqin', heat: 'kuchli issiq', hot: 'issiq', storm: 'bo‘ron', wind: 'kuchli shamol' },
        none: 'Bu viloyat stansiyalaridan yangi xabar yo‘q.', fogw: '🌫 tuman {h} (ko‘rinish {v} km dan)', pr: '💧 {mm} mm', wind: '💨 {w} m/s gacha', src: 'Manba: meteostansiyalar SYNOP xabarlari (JMT), har 3 soatda.' } };
async function evYesterday(env, chat, L, rid) {
  const X = EVY[L], back = { inline_keyboard: [[{ text: EVT[L].byest, callback_data: `EV:${L}:yest` }]] };
  let D = null; try { D = await (await fetch(`${EVRAW}/obs/stations_days.json?t=${Math.floor(Date.now() / 300e3)}`)).json(); } catch (e) {}
  const ws = D && D.regions && D.regions[rid] || [], reg = EVREG.find(r => String(r[0]) === rid) || [0, '', ''];
  if (!ws.length) return tg(env, 'sendMessage', { chat_id: chat, text: X.none, reply_markup: back });
  const f = v => v == null ? '—' : (v > 0 ? '+' : '') + Math.round(v), out = [X.title.replace('{r}', L === 'uz' ? reg[2] : reg[1])];
  for (const w of ws.slice(0, 6)) {
    const s = D.stations[w]; out.push('', `<b>${s[L] || s.ru}</b>`);
    D.days.forEach((day, i) => {
      const d = s.days[day]; if (!d) return;
      const bits = [`${f(d.t_min)}…${f(d.t_max)}°`];
      if (d.pr != null && d.pr > 0) bits.push(X.pr.replace('{mm}', String(d.pr).replace('.', ',')));
      if (d.fog_hours.length) bits.push(X.fogw.replace('{h}', String(d.fog_hours[0]).padStart(2, '0') + '–' + String(d.fog_hours[d.fog_hours.length - 1] + 3).padStart(2, '0')).replace('{v}', String(d.vis_min).replace('.', ',')));
      if (d.wind_max >= 8) bits.push(X.wind.replace('{w}', d.wind_max));
      const why = d.why.map(k => X.why[k] || k).join(', ');
      out.push(`${i === 0 ? X.d0 : X.d1.replace('{h}', d.last)}: ${bits.join(' · ')} — ${X.imp[d.impact]}${why ? ' (' + why + ')' : ''}`);
    });
  }
  out.push('', `<i>${X.src}</i>`);
  return tg(env, 'sendMessage', { chat_id: chat, text: out.join('\n').slice(0, 4000), parse_mode: 'HTML', reply_markup: back });
}
async function evPoints(env) { try { return await (await fetch(`${EVRAW}/ev/points.json?t=${Math.floor(Date.now() / 300e3)}`)).json(); } catch (e) { return null; } }
function evCaption(L, P, name, s, dname) {  // a point's next 12 hours in a few lines
  const X = EVT[L], hrs = P.hours, t = s.t, n = t.length, f = v => (v > 0 ? '+' : '') + Math.round(v);
  const out = [`📍 <b>${name}</b>${dname ? ' · ' + X.fin.replace('{d}', dname) : ''}`, `🌡 ${X.fnow} ${f(t[0])}° · ` + (Math.min(...t) < t[0] - 1 ? X.fnight.replace('{t}', f(Math.min(...t))) : X.fday.replace('{t}', f(Math.max(...t))))];
  const wet = s.pr.map((v, i) => v >= 0.1 ? i : -1).filter(i => i >= 0);
  if (wet.length) { const mm = s.pr.reduce((a, b) => a + b, 0), snow = t[wet[0]] <= 0.5; out.push((snow ? X.fsnow : X.frain).replace('{a}', hrs[wet[0]]).replace('{b}', hrs[Math.min(n - 1, wet[wet.length - 1] + 1)] || hrs[n - 1]).replace('{mm}', mm < 1 ? mm.toFixed(1) : Math.round(mm))); }
  else out.push(X.fdry);
  const fg = s.fog.map((v, i) => v >= 0.5 ? i : -1).filter(i => i >= 0);
  if (fg.length) out.push(X.ffog.replace('{a}', hrs[fg[0]]).replace('{b}', hrs[Math.min(n - 1, fg[fg.length - 1] + 1)]));
  return out.join('\n');
}
async function evPlaceVideo(env, chat, L, rid, caption) {  // the region's video with the place's forecast under it
  const X = EVT[L]; let meta = {}; try { meta = await (await fetch(`${EVRAW}/ev/meta.json?t=${Math.floor(Date.now() / 300e3)}`)).json(); } catch (e) {}
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const r = await tg(env, 'sendVideo', { chat_id: chat, video: `${EVRAW}/ev/reg/${rid}_${L}.mp4?v=${encodeURIComponent(meta.made || Math.floor(Date.now() / 1800e3))}`, caption: caption.slice(0, 1000), parse_mode: 'HTML', supports_streaming: true, width: 1080, height: 1920, reply_markup: evKb(L) });
  if (!r || !r.ok) return tg(env, 'sendMessage', { chat_id: chat, text: caption + '\n\n' + X.err, parse_mode: 'HTML', reply_markup: evKb(L) });
  return r;
}
async function sendEv(env, chat, lang, which) {
  const L = lang === 'uz' ? 'uz' : 'ru', X = EVT[L], fill = (s, o) => s.replace(/\{(\w+)\}/g, (_, k) => o[k] ?? '');
  let meta = {}; try { meta = await (await fetch(`${EVRAW}/ev/meta.json?t=${Math.floor(Date.now() / 300e3)}`)).json(); } catch (e) {}
  let url, cap;
  if (which === 'yest') return tg(env, 'sendMessage', { chat_id: chat, text: X.pyest, reply_markup: evRegKb(L, 'y') });
  if (/^y\d+$/.test(which)) return evYesterday(env, chat, L, which.slice(1));
  if (which === 'place') return tg(env, 'sendMessage', { chat_id: chat, text: X.pplace, reply_markup: { inline_keyboard: [[{ text: X.bcity, callback_data: `EV:${L}:city` }, { text: X.bregion, callback_data: `EV:${L}:regs` }], [{ text: X.bdist, callback_data: `EV:${L}:dreg` }, { text: X.bvil, callback_data: `EV:${L}:vil` }]] } });
  if (which === 'regs') return tg(env, 'sendMessage', { chat_id: chat, text: X.preg, reply_markup: evRegKb(L) });
  if (which === 'dreg') return tg(env, 'sendMessage', { chat_id: chat, text: X.pdreg, reply_markup: evRegKb(L, 'd') });
  if (which === 'vil') return tg(env, 'sendMessage', { chat_id: chat, text: X.pvil, parse_mode: 'HTML' });
  if (which === 'city' || /^[cdq]/.test(which)) {
    const P = await evPoints(env); if (!P) return tg(env, 'sendMessage', { chat_id: chat, text: X.err });
    if (which === 'city') return tg(env, 'sendMessage', { chat_id: chat, text: X.pcity, reply_markup: { inline_keyboard: two(P.towns.map((t, i) => ({ text: t[L], callback_data: `EV:${L}:c${i}` }))) } });
    if (which[0] === 'c') { const t = P.towns[+which.slice(1)]; if (!t) return; return evPlaceVideo(env, chat, L, t.rid, evCaption(L, P, t[L], t)); }
    if (which[0] === 'd') { const id = which.slice(1), ds = P.districts[id] || []; return tg(env, 'sendMessage', { chat_id: chat, text: X.pdist, reply_markup: { inline_keyboard: two(ds.map((d, j) => ({ text: d[L], callback_data: `EV:${L}:q${id}_${j}` }))) } }); }
    if (which[0] === 'q') { const [id, j] = which.slice(1).split('_'), d = (P.districts[id] || [])[+j]; if (!d) return; return evPlaceVideo(env, chat, L, id, evCaption(L, P, d[L], d)); }
  }
  if (which === 'obs') { url = `${EVRAW}/obs/obs_${L}.mp4?v=${Math.floor(Date.now() / 1800e3)}`; cap = X.cobs; }
  else if (/^r\d+$/.test(which)) {
    const id = which.slice(1), nm = (meta.regions && meta.regions[id] && meta.regions[id][L]) || (EVREG.find(r => String(r[0]) === id) || [0, '', ''])[L === 'uz' ? 2 : 1];
    url = `${EVRAW}/ev/reg/${id}_${L}.mp4?v=${encodeURIComponent(meta.made || Math.floor(Date.now() / 1800e3))}`; cap = fill(X.creg, { r: nm });
  }
  else {
    const k = which === '3d' ? '3d' : which === '7d' ? '7d' : '12h', m = meta[k] || {};
    url = `${EVRAW}/ev/${k}_${L}.mp4?v=${encodeURIComponent(meta.made || Math.floor(Date.now() / 1800e3))}`;
    const run = (meta.run || '').replace(/^(\d{4})-(\d\d)-(\d\d)T(\d\d)Z$/, '$3.$2 $4:00');
    const made = meta.made ? new Date(Date.parse(meta.made.replace(/Z$/, ':00Z')) + 5 * 3600e3) : null;
    const mt = made && !isNaN(made) ? `${String(made.getUTCDate()).padStart(2, '0')}.${String(made.getUTCMonth() + 1).padStart(2, '0')} ${String(made.getUTCHours()).padStart(2, '0')}:${String(made.getUTCMinutes()).padStart(2, '0')}` : '';
    cap = [k === '12h' ? X.c12 : k === '7d' ? X.c7 : X.c3, k === '7d' ? '' : m.wettest && m.wettest[1] >= 1 ? fill(X.wet, { t: m.wettest[0], mm: Math.round(m.wettest[1]) }) : X.dry, meta.run ? fill(X.run, { r: run, m: mt }) : ''].filter(Boolean).join('\n');
  }
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  const r = await tg(env, 'sendVideo', { chat_id: chat, video: url, caption: cap, parse_mode: 'HTML', supports_streaming: true, width: 1080, height: 1920, reply_markup: evKb(L) });
  if (!r || !r.ok) return tg(env, 'sendMessage', { chat_id: chat, text: X.err, reply_markup: evKb(L) });
  return r;
}

/* ---------- the gate: the channel's subscription (getChatMember), the place, the notifications ----------
   Nobody uses the bot (forecast, maps, videos, settings, menu, buttons) without a real membership of the channel and a confirmed place;
   scheduled messages (notifTick, watchTick) go only to subscribed people with a saved place whose notifications are not turned off. */
const REQ_CH = CHAN, REQ_URL = 'https://t.me/osmon_obhavo';
const GX = {
  uz: { sub: '📢 Kanalga obuna bo‘lish', chk: '✅ Obunani tekshirish', need: '🔒 <b>Osmon</b> — ob-havo prognozi.\nBotdan foydalanish uchun @osmon_obhavo kanaliga obuna bo‘ling, so‘ng «Obunani tekshirish» tugmasini bosing.', again: '🔒 Siz @osmon_obhavo kanalidan chiqib ketgansiz — bot sizga prognoz va xabarlar yubormaydi. Qayta obuna bo‘ling va «Obunani tekshirish» tugmasini bosing.', no: 'Obuna topilmadi. Avval kanalga obuna bo‘ling.', ok: '✅ Obuna tasdiqlandi!',
    askLoc: '📍 Endi joylashuvingizni yuboring — prognoz aynan sizning joyingiz uchun bo‘ladi.\nYoki shahar yoki qishloq nomini yozing.', btnLoc: '📍 Mening joylashuvimni yuborish', found: '📍 Topildi: <b>{c}</b>\n🌍 {n}\n🕒 Vaqt mintaqasi: {z}\n\nBu to‘g‘rimi?', yes: '✅ Ha, to‘g‘ri', chg: '✏️ Joylashuvni o‘zgartirish', saved: '✅ Joylashuv saqlandi: <b>{c}</b>', pick: '📍 Joyni tanlang:', nf: 'Bunday joy topilmadi. Boshqa nom yozing yoki 📍 joylashuvingizni yuboring.', gpsErr: 'Joylashuvni aniqlab bo‘lmadi. Shahar nomini yozing.',
    nbtn: '🔔 Ob-havo prognozi haqida xabar berish', non: 'Prognoz xabarlari yoqilgan ✅', noff: '🔕 Xabarlarni o‘chirish', nask: '🔔 Har kuni ob-havo prognozini yuboraymi — tasdiqlangan joyingiz uchun?', nOn: '✅ Prognoz xabarlari yoqildi: <b>{c}</b>.', nOff: '🔕 Prognoz xabarlari o‘chirildi. Qayta yoqish — «🔔 Ob-havo prognozi haqida xabar berish».', later: 'Keyinroq', menu: 'Asosiy menyu 👇' },
  ru: { sub: '📢 Подписаться на канал', chk: '✅ Проверить подписку', need: '🔒 <b>Osmon</b> — прогноз погоды.\nЧтобы пользоваться ботом, подпишитесь на канал @osmon_obhavo и нажмите «Проверить подписку».', again: '🔒 Вы отписались от канала @osmon_obhavo — бот не показывает вам прогноз и не отправляет уведомления. Подпишитесь снова и нажмите «Проверить подписку».', no: 'Подписка не найдена. Сначала подпишитесь на канал.', ok: '✅ Подписка подтверждена!',
    askLoc: '📍 Теперь отправьте своё местоположение — прогноз будет для вашего места.\nИли напишите название города или села.', btnLoc: '📍 Отправить моё местоположение', found: '📍 Найдено: <b>{c}</b>\n🌍 {n}\n🕒 Часовой пояс: {z}\n\nВсё верно?', yes: '✅ Да, верно', chg: '✏️ Изменить местоположение', saved: '✅ Местоположение сохранено: <b>{c}</b>', pick: '📍 Выберите место:', nf: 'Такое место не найдено. Напишите другое название или отправьте 📍 местоположение.', gpsErr: 'Не удалось определить место. Напишите название города.',
    nbtn: '🔔 Уведомлять о прогнозе', non: 'Уведомления о прогнозе включены ✅', noff: '🔕 Отключить уведомления', nask: '🔔 Присылать прогноз погоды для вашего подтверждённого места?', nOn: '✅ Уведомления о прогнозе включены: <b>{c}</b>.', nOff: '🔕 Уведомления о прогнозе отключены. Включить снова — «🔔 Уведомлять о прогнозе».', later: 'Позже', menu: 'Главное меню 👇' },
  en: { sub: '📢 Subscribe to the channel', chk: '✅ Check subscription', need: '🔒 <b>Osmon</b> — weather forecast.\nTo use the bot, subscribe to the channel @osmon_obhavo and press “Check subscription”.', again: '🔒 You have left the channel @osmon_obhavo — the bot no longer shows you forecasts or sends notifications. Subscribe again and press “Check subscription”.', no: 'Subscription not found. Subscribe to the channel first.', ok: '✅ Subscription confirmed!',
    askLoc: '📍 Now send your location — the forecast will be for your place.\nOr type the name of a city or village.', btnLoc: '📍 Send my location', found: '📍 Found: <b>{c}</b>\n🌍 {n}\n🕒 Time zone: {z}\n\nIs this correct?', yes: '✅ Yes, correct', chg: '✏️ Change location', saved: '✅ Location saved: <b>{c}</b>', pick: '📍 Choose the place:', nf: 'No such place found. Type another name or send your 📍 location.', gpsErr: 'Could not determine the place. Type a city name.',
    nbtn: '🔔 Notify me about forecasts', non: 'Forecast notifications enabled ✅', noff: '🔕 Turn off notifications', nask: '🔔 Send you the weather forecast for your confirmed place?', nOn: '✅ Forecast notifications enabled: <b>{c}</b>.', nOff: '🔕 Forecast notifications turned off. To turn them on again — “🔔 Notify me about forecasts”.', later: 'Later', menu: 'Main menu 👇' } };
const gx = l => GX[l] || GX.ru;
const SUBKB = l => ({ inline_keyboard: [[{ text: gx(l).sub, url: REQ_URL }], [{ text: gx(l).chk, callback_data: `SC:${l}`, style: 'primary' }]] });
const GOOD = new Set(['member', 'administrator', 'creator']);
async function uset(env, id, f) {  // a few columns of a user
  await db(env); const ks = Object.keys(f); if (!ks.length) return;
  await env.DB.prepare(`UPDATE users SET ${ks.map((k, i) => `${k} = ?${i + 2}`).join(', ')} WHERE chat_id = ?1`).bind(id, ...ks.map(k => f[k] ?? null)).run();
}
// the real check: getChatMember on the required channel; a result is kept 60 s (several buttons in a row), "fresh" always asks Telegram
// VIP: these people use the bot fully without the channel subscription (Telegram usernames, lower case; more can be added in the meta key «vip», comma-separated)
const VIP_USERS = new Set(['erkin_ikramovich']);
async function isVip(env, uid) {
  const u = env.__from && env.__from.id === uid ? null : await getUser(env, uid).catch(() => null), un = String((env.__from && env.__from.id === uid ? env.__from.username : u && u.username) || '').toLowerCase().replace(/^@/, ''); if (!un) return false;
  if (VIP_USERS.has(un)) return true;
  const extra = ((await kv(env, 'vip').catch(() => null)) || '').toLowerCase().split(/[\s,]+/).map(x => x.replace(/^@/, '')).filter(Boolean); return extra.includes(un);
}
async function isMember(env, uid, fresh = false, keepMin = 1) {
  if (await isVip(env, uid)) return true;
  const ck = `sm_${uid}`, c = (await kv(env, ck).catch(() => null)) || '';
  if (!fresh && c) { const [t, v] = c.split(':'); if (Date.now() - +t < keepMin * 60e3) return v === '1'; }
  const r = await tg(env, 'getChatMember', { chat_id: REQ_CH, user_id: uid });
  let ok;
  if (r.ok) ok = GOOD.has(r.result.status) || (r.result.status === 'restricted' && r.result.is_member === true);
  else if (/user not found|participant_id_invalid/i.test(r.description || '')) ok = false;
  else { console.log('getChatMember', uid, r.description); const u = await getUser(env, uid).catch(() => null); return !!(u && u.sub_ok === 1); }  // Telegram itself failed (not a "left" answer): keep what was known, never invent access
  await setKv(env, ck, `${Date.now()}:${ok ? 1 : 0}`);
  const nowI = new Date().toISOString(); await uset(env, uid, ok ? { sub_ok: 1, sub_at: nowI, sub_chk: nowI } : { sub_ok: 0, sub_chk: nowI }).catch(() => {});
  if (!ok) await env.DB.prepare("UPDATE watch SET on_ = 0 WHERE chat_id = ?1 AND on_ = 1").bind(uid).run().catch(() => {});  // no warnings to someone who left (they come back when he subscribes again)
  return ok;
}
async function subPrompt(env, chat, lang, left) {
  return tg(env, 'sendMessage', { chat_id: chat, text: left ? gx(lang).again : gx(lang).need, parse_mode: 'HTML', reply_markup: SUBKB(lang) });
}
// people who were in the bot before this: the saved place counts as confirmed
async function migrateUser(env, u) {
  if (!u || u.reg) return u;
  const pl = u.place ? (() => { try { return JSON.parse(u.place); } catch (e) { return null; } })() : null, f = { reg: pl ? 'done' : 'sub' };
  if (pl && pl.length === 2) { f.lat = +pl[0]; f.lon = +pl[1]; f.loc_ok = 1; const np = await nearestPlace(env, +pl[0], +pl[1], 60).catch(() => null); if (np) { f.city = pname(np, u.lang || 'ru'); f.country = np[4]; } }
  await uset(env, u.chat_id, f); return { ...u, ...f };
}
const tzOf = async (env, lat, lon) => { try { const j = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&current=temperature_2m&timezone=auto&forecast_days=1`, { signal: AbortSignal.timeout(4000) }).then(r => r.json()); const o = j.utc_offset_seconds / 3600; return `${j.timezone} (UTC${o >= 0 ? '+' : '−'}${Math.abs(o)})`; } catch (e) { return ''; } };
async function setPending(env, chat, lang, lat, lon, place) {  // a found place: waits for "yes, correct"
  let city, cc;
  if (place) { city = pname(place, lang); cc = place[4]; } else { const wi = await whereIs(env, lat, lon, lang).catch(() => null), np = wi ? null : await nearestPlace(env, lat, lon, 60); city = wi ? wi.short : np ? pname(np, lang) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`; cc = (wi && wi.cc) || (np && np[4]) || ''; }
  const z = await tzOf(env, lat, lon), nm = (NAMES[cc] && NAMES[cc][lang]) || cc || '—';
  await uset(env, chat, { p_lat: lat, p_lon: lon, p_city: city, p_country: cc, p_tz: z });
  return tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).found.replace('{c}', esc(city)).replace('{n}', esc(nm)).replace('{z}', esc(z || '—')), parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: gx(lang).yes, callback_data: `LC:${lang}:y`, style: 'success' }], [{ text: gx(lang).chg, callback_data: `LC:${lang}:n` }]] } });
}
const locAsk = (env, chat, lang) => tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).askLoc, parse_mode: 'HTML', reply_markup: { keyboard: [[{ text: gx(lang).btnLoc, request_location: true }]], resize_keyboard: true, one_time_keyboard: true } });
async function locStage(env, msg, u, lang) {  // a subscribed person without a confirmed place: the GPS point or a typed name, nothing else
  const chat = msg.chat.id, text = (msg.text || '').trim();
  if (msg.location) return setPending(env, chat, lang, msg.location.latitude, msg.location.longitude, null);
  if (text && !text.startsWith('/') && text !== gx(lang).btnLoc) {
    const found = await searchPlaces(env, text);
    if (!found.length) return tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).nf });
    if (found.length === 1) return setPending(env, chat, lang, found[0][5], found[0][6], found[0]);
    return tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).pick, reply_markup: { inline_keyboard: found.map(p => [{ text: `${FLAG[p[4]] || '📍'} ${pname(p, lang)}${NAMES[p[4]] ? ', ' + NAMES[p[4]][lang] : ''}`, callback_data: `LP:${lang}:${(+p[5]).toFixed(3)}:${(+p[6]).toFixed(3)}` }]) } });
  }
  return locAsk(env, chat, lang);
}
// the next step of the registration for this person: channel → place → (offer notifications) → the main menu
async function proceed(env, chat, from, lang) {
  let u = await migrateUser(env, await getUser(env, chat));
  if (!(await isMember(env, chat, true))) return subPrompt(env, chat, lang, !!(u && u.sub_at));
  if (!u || u.loc_ok !== 1) return locAsk(env, chat, lang);
  return mainMenu(env, chat, lang, u);
}
async function mainMenu(env, chat, lang, u) {
  await tg(env, 'sendMessage', { chat_id: chat, text: HELP[lang], parse_mode: 'HTML', reply_markup: helpKb(lang) });
  return tg(env, 'sendMessage', { chat_id: chat, text: T[lang].pick, reply_markup: countryRk(lang) });
}
async function gateMsg(msg, env) {  // true = the message may go on to the bot
  const chat = msg.chat, admin = await kv(env, 'admin'); if (String(chat.id) === admin) return true;
  let u = await getUser(env, chat.id);
  if (!u || !u.lang) { await saveUser(env, chat.id, who(msg.from)); await langPrompt(env, chat.id); return false; }
  const lang = T[u.lang] ? u.lang : 'ru'; u = await migrateUser(env, u);
  if (!(await isMember(env, chat.id))) { await subPrompt(env, chat.id, lang, !!u.sub_at); return false; }
  if (u.loc_ok !== 1) { await locStage(env, msg, u, lang); return false; }
  return true;
}
const ACK_OWN = new Set(['SC', 'Z', 'T', 'V', 'DC', 'Q', 'O', 'OP', 'OA', 'EV', 'FH']);  // these answer the callback themselves (with a text or an alert)
const GATE_FREE = new Set(['S', 'LS', 'SC', 'LC', 'LP', 'NY']);  // the language buttons and the registration's own buttons
async function gateCb(cb, env) {
  const chat = cb.message.chat, kind = cb.data.split(':')[0], admin = await kv(env, 'admin'); if (String(chat.id) === admin || GATE_FREE.has(kind)) return true;
  let u = await getUser(env, chat.id);
  if (!u || !u.lang) { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); await langPrompt(env, chat.id); return false; }
  const lang = T[u.lang] ? u.lang : 'ru'; u = await migrateUser(env, u);
  if (!(await isMember(env, chat.id))) { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: gx(lang).no, show_alert: true }); await subPrompt(env, chat.id, lang, !!u.sub_at); return false; }
  if (u.loc_ok !== 1) { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); await locAsk(env, chat.id, lang); return false; }
  return true;
}
async function regCb(cb, env) {  // SC check the subscription · LP a place from the list · LC y/n confirm the place · NY notifications on/off/later
  const chat = cb.message.chat, [kind, l0, id] = cb.data.split(':'), lang = ['uz', 'ru', 'en'].includes(l0) ? l0 : 'ru', X = gx(lang);
  if (kind === 'SC') {
    if (!(await isMember(env, chat.id, true))) return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: X.no, show_alert: true });
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: X.ok });
    await tg(env, 'editMessageText', { chat_id: chat.id, message_id: cb.message.message_id, text: X.ok }).catch(() => {});
    await uset(env, chat.id, { sub_ok: 1 }).catch(() => {});
    return proceed(env, chat.id, cb.from, lang);
  }
  await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
  if (!(await isMember(env, chat.id))) return subPrompt(env, chat.id, lang, true);
  if (kind === 'LP') { const [, , la, lo] = cb.data.split(':'); const np = await nearestPlace(env, +la, +lo, 3); return setPending(env, chat.id, lang, +la, +lo, np); }
  const u = await getUser(env, chat.id);
  if (kind === 'LC') {
    if (id === 'n') { await uset(env, chat.id, { p_lat: null, p_lon: null, loc_ok: 0 }); return locAsk(env, chat.id, lang); }
    if (!u || u.p_lat == null) return locAsk(env, chat.id, lang);
    await uset(env, chat.id, { lat: u.p_lat, lon: u.p_lon, city: u.p_city, country: u.p_country, tz: u.p_tz, loc_ok: 1, reg: 'done', place: JSON.stringify([u.p_lat, u.p_lon]) });
    await tg(env, 'editMessageText', { chat_id: chat.id, message_id: cb.message.message_id, text: X.saved.replace('{c}', esc(u.p_city || '')), parse_mode: 'HTML' }).catch(() => {});
    if (u.notif_on === 1) return mainMenu(env, chat.id, lang, u);
    return tg(env, 'sendMessage', { chat_id: chat.id, text: X.nask, reply_markup: { inline_keyboard: [[{ text: X.nbtn, callback_data: `NY:${lang}:on`, style: 'primary' }], [{ text: X.later, callback_data: `NY:${lang}:later` }]] } });
  }
  if (kind === 'NY') {
    if (id === 'on') await notifFc(env, chat.id, lang, true); else if (id === 'off') await notifFc(env, chat.id, lang, false);
    if (id !== 'off') return mainMenu(env, chat.id, lang, u);
  }
}
async function notifFc(env, chat, lang, on) {  // "Notify me about forecasts": the morning forecast and the weather warnings of the confirmed place; off: all of it
  const u = await getUser(env, chat); if (!u || u.loc_ok !== 1) return;
  if (on) {
    await uset(env, chat, { notif_on: 1 });
    await env.DB.prepare("INSERT OR IGNORE INTO notif (chat_id, sec, hour, lang, region, last_day, added) VALUES (?1, 'brief', 7, ?2, ?3, ?4, ?5)").bind(chat, lang, (NAMES[u.country] && u.country) || (NAMES[u.region] && u.region) || 'UZ', todayTZ(), new Date().toISOString()).run();
    await watchSet(env, chat, { lat: u.lat, lon: u.lon, name: u.city || '', lang, on_: 1, asked: todayTZ() });
    return tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).nOn.replace('{c}', esc(u.city || '')), parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: gx(lang).noff, callback_data: `NY:${lang}:off` }]] } });
  }
  await uset(env, chat, { notif_on: 0 });
  await env.DB.prepare('DELETE FROM notif WHERE chat_id = ?1').bind(chat).run(); await watchSet(env, chat, { on_: 0, asked: todayTZ() });
  return tg(env, 'sendMessage', { chat_id: chat, text: gx(lang).nOff });
}
// before every scheduled message to a person: still in the channel, a saved place, notifications not turned off (the channel itself and groups are not people)
async function canNotify(env, chat) {
  if (!(chat > 0) || chat === CHAN) return true;
  const u = await migrateUser(env, await getUser(env, chat).catch(() => null)); if (!u || !u.lang) return false;
  if (u.loc_ok !== 1 || u.notif_on === 0) return false;
  const was = u.sub_ok, ok = await isMember(env, chat, false, 30);
  if (!ok && was === 1) await subPrompt(env, chat, u.lang, true).catch(() => {});  // he has just left: once, the message with the two buttons
  return ok;
}
// every cron run: 15 people (the longest unchecked first) are asked from Telegram — the ones who left stop getting anything at once
async function subSweepTick(env) {
  await db(env);
  const rows = (await env.DB.prepare("SELECT chat_id, lang, sub_ok FROM users WHERE chat_id > 0 AND lang IS NOT NULL AND seen > ?1 ORDER BY COALESCE(sub_chk, '') LIMIT 8").bind(new Date(Date.now() - 183 * 864e5).toISOString()).all()).results || [];
  for (const u of rows) {
    const ok = await isMember(env, u.chat_id, true);
    if (!ok && u.sub_ok === 1) await subPrompt(env, u.chat_id, T[u.lang] ? u.lang : 'ru', true).catch(() => {});
  }
}
// a person who writes to the bot gets the new menu at once (after the answer to what they wrote), once; the rest get it from the minute tick
async function kbSend(env, chat, lang, region) {
  const ins = await env.DB.prepare('INSERT OR IGNORE INTO meta (k, v) VALUES (?1, ?2)').bind(`kb4_${chat}`, String(Date.now())).run();
  if (!ins.meta || !ins.meta.changes) return false;
  const L = ['ru', 'uz', 'en'].includes(lang) ? lang : 'ru';
  const rm = await tg(env, 'sendMessage', { chat_id: chat, text: '🌐', disable_notification: true, reply_markup: { remove_keyboard: true } }).catch(() => null);  // the old keyboard under the input field is taken away (a message of its own, deleted at once)
  if (rm && rm.result) await tg(env, 'deleteMessage', { chat_id: chat, message_id: rm.result.message_id }).catch(() => {});
  const r = await tg(env, 'sendMessage', { chat_id: chat, text: KBR[L], disable_notification: true, reply_markup: replyKb(env, L, NAMES[region] ? region : 'UZ') });
  return !!(r && r.ok);
}
function useKey(up) {  // what was used — a button, a command, a deep link — as a short key, no user data (counted per day in «uses»)
  const cb = up.callback_query; if (cb) { const d = String(cb.data || ''); return 'cb:' + (d.split(':').slice(0, /^(FD|FV|V|M|R|P|W|C|A|Q|T|H|G|X)$/.test(d.split(':')[0]) ? 1 : 1).join(':') || '?').slice(0, 24); }
  const m = up.message; if (!m || !m.text) return null; const t = m.text.trim();
  if (t.startsWith('/')) { const [c, arg] = t.split(/\s+/); const a = (arg || '').replace(/^(ru|en|uz)_/, '$1_*').replace(/_(uz|ru|en)$/, '').replace(/\d{5,}/g, '#').slice(0, 20); return 'cmd:' + c.replace(/@\w+$/, '').slice(0, 16) + (a ? ' ' + a : ''); }
  return /^\p{Extended_Pictographic}/u.test(t) && t.length < 48 ? 'kb:' + t.slice(0, 32) : null;  // the reply-keyboard buttons start with an emoji; free text (city names) is not kept
}
async function handle(up, env) {
  const m_ = up.message || (up.callback_query && up.callback_query.message), cid = m_ && m_.chat && m_.chat.type === 'private' ? m_.chat.id : 0;
  let pre = null; if (cid && env.DB) { await db(env); pre = await env.DB.prepare('SELECT lang, region FROM users WHERE chat_id = ?1').bind(cid).first().catch(() => null); }
  env.__from = (up.message && up.message.from) || (up.callback_query && up.callback_query.from) || null;
  env.__lp = !!(up.callback_query && /^(RSY|LS|S):/.test(up.callback_query.data || '')); const r = await handle0(up, env);
  if (env.DB && (cid || (up.callback_query && up.callback_query.message))) { try { const k = useKey(up); if (k) await env.DB.prepare("INSERT INTO uses (day, k, n) VALUES (?1, ?2, 1) ON CONFLICT(day, k) DO UPDATE SET n = n + 1").bind(todayTZ(), k).run(); } catch (e) { console.log('uses', e && e.message); } }
  if (cid && env.DB) { try { if (pre && pre.lang && !env.__lp) await kbSend(env, cid, pre.lang, pre.region); else await env.DB.prepare('INSERT OR IGNORE INTO meta (k, v) VALUES (?1, ?2)').bind(`kb4_${cid}`, 'new').run(); } catch (e) { console.log('kbSend', e && e.message); } }
  return r;
}
async function handle0(up, env) {
  if (up.my_chat_member) return memberChange(up.my_chat_member, env);
  if (up.pre_checkout_query) return tg(env, 'answerPreCheckoutQuery', { pre_checkout_query_id: up.pre_checkout_query.id, ok: true });
  if (up.message && up.message.successful_payment) return routePayment(env, up.message);
  const msg = up.message || up.channel_post, cb = up.callback_query;
  // a button pressed under a channel post must never answer INTO the channel (the answer would be a public post for everyone): send the person to the bot instead
  if (cb && cb.message && (cb.message.chat.type === 'channel' || cb.message.chat.id === CHAN)) {
    const L = (String(cb.data || '').split(':')[1] || ''), lang = ['uz', 'ru', 'en'].includes(L) ? L : 'uz';
    return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, url: `https://t.me/ObHavo_ECMWF_bot?start=ch_${lang}` }).catch(() => tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: { uz: 'Botda oching: @ObHavo_ECMWF_bot', ru: 'Откройте в боте: @ObHavo_ECMWF_bot', en: 'Open in the bot: @ObHavo_ECMWF_bot' }[lang], show_alert: true }));
  }
  // the same video button twice in a row (a double tap, or Telegram delivering one tap again) sends the video twice: the second one inside 15 s is dropped
  if (cb && cb.data && cb.message && env.DB && /^(SV|ST|CV|TV|EV|DV|AV|MV|TJ|FG|AQV|RV|CAM|VP|MP|WV|GF)\b|^(SV|ST|CV|TV|EV|DV|AV|MV|TJ|FG|AQV|RV|CAM|VP|MP|WV|GF):/.test(cb.data)) {
    const lk = `lk_${cb.message.chat.id}_${cb.data}`, t0 = +(await kv(env, lk) || 0);
    if (Date.now() - t0 < 15e3) return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
    await setKv(env, lk, String(Date.now()));
  }
  if (msg && msg.chat.type === 'private') { if (!(await gateMsg(msg, env))) return; return privateMsg(msg, env); }
  if (msg && msg.text) {
    const chat = msg.chat, group = chat.type !== 'private';
    const cmd = (msg.text.trim().match(/^\/(\w+)(@\w+)?/) || [])[1];
    if (group) {
      if (cmd === 'sozla' || cmd === 'settings' || cmd === 'start') {
        if (!(await isAdmin(env, chat, msg.from, msg.sender_chat))) { const s = await sub(env, chat.id); return tg(env, 'sendMessage', { chat_id: chat.id, text: T[(s && s.lang) || 'ru'].gAdm, reply_to_message_id: msg.message_id }); }
        return tg(env, 'sendMessage', { chat_id: chat.id, text: T.uz.gLang + ' / ' + T.ru.gLang, reply_markup: langKb('GL') });
      }
      if (cmd === 'notify' || cmd === 'xabar' || cmd === 'bildirim') {
        const s = await sub(env, chat.id), lg = (s && s.lang) || 'ru';
        if (!(await isAdmin(env, chat, msg.from, msg.sender_chat))) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lg].gAdm, reply_to_message_id: msg.message_id });
        return groupNotif(env, chat.id, lg);
      }
      if (cmd === 'help') { const s = await sub(env, chat.id); return tg(env, 'sendMessage', { chat_id: chat.id, text: HELP[(s && s.lang) || 'ru'], parse_mode: 'HTML' }); }
      if (cmd === 'bugun' || cmd === 'today') { const s = await sub(env, chat.id), regs = regionsOf(s).length ? regionsOf(s) : ['UZ']; for (const r of regs) await sendToday(env, chat.id, s ? s.lang : cmd === 'today' ? 'ru' : 'uz', r, true); return; }
      return;
    }
  }
  if (!cb) return;
  const chat = cb.message.chat, [kind, lang0, id] = cb.data.split(':'), lang = lang0 === 'tr' ? 'en' : lang0;
  // the button's spinner stops at once: the answer goes out first (not awaited), the work follows; only the kinds that answer with their own text/alert wait for their handler
  if (chat.type === 'private' && !ACK_OWN.has(kind)) ctxLog(env, tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }));
  if (chat.type === 'private') { if (['SC', 'LC', 'LP', 'NY'].includes(kind)) return regCb(cb, env); if (!(await gateCb(cb, env))) return; }
  if (kind === 'MA' && id === 'maps') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return mapsMenu(env, chat.id, lang, (await getUser(env, chat.id).catch(() => null) || {}).region); }
  if (kind === 'MA' && id === 'langpick') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return tg(env, 'sendMessage', { chat_id: chat.id, text: '🌐 Tilni tanlang · Выберите язык · Choose the language', reply_markup: langKb('LS') }); }  // settings → language (it used to fall into the mountains' handler)
  if (kind === 'MA' && id === 'wkpick') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return fdMenu(env, chat.id, lang); }
  if (false) { return tg(env, 'sendMessage', { chat_id: chat.id, text: (WKX[lang] || WKX.ru).pick, reply_markup: weeksKb(lang) }); }
  if (kind === 'MA' && ((RKL[lang] && RKL[lang][id]) || (RKS[lang] && RKS[lang][id]))) { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return handle({ message: { chat, from: cb.from, text: (RKL[lang] && RKL[lang][id]) || RKS[lang][id], message_id: cb.message.message_id } }, env); }  // a menu button = its keyboard button
  if (['GL', 'GT', 'GD', 'GH'].includes(kind)) {  // group settings (GF, the GIF button, is not one of them: everyone may press it): GL language → GT toggle countries → GD done → GH hour
    if (!(await isAdmin(env, chat, cb.from))) return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: T[lang].gAdm, show_alert: true });
    const cur = await sub(env, chat.id);
    let sel = regionsOf(cur); const hour = cur && cur.post_hour != null ? cur.post_hour : POST_HOUR, last = cur && cur.last_run;
    if (kind === 'GL') { if (!sel.length) sel = ['UZ']; await saveSub(env, chat, sel, lang, last, hour); }
    if (kind === 'GT') { sel = sel.includes(id) ? sel.filter(r => r !== id) : [...sel, id]; await saveSub(env, chat, sel, lang, last, hour); }
    if (kind === 'GD' && !sel.length) return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: T[lang].gNone, show_alert: true });
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
    const edit = (text, kb, html) => tg(env, 'editMessageText', { chat_id: chat.id, message_id: cb.message.message_id, text, ...(kb ? { reply_markup: kb } : {}), ...(html ? { parse_mode: 'HTML' } : {}) });
    if (kind === 'GL' || kind === 'GT') return edit(T[lang].gMulti, multiKb(lang, sel));
    if (kind === 'GD') return edit(T[lang].time, timeKb(lang, hour));
    // GH: hour chosen. Today's post is sent right now; the daily ones start tomorrow
    const h = +id;
    await saveSub(env, chat, sel, lang, todayTZ(), h);
    await edit(T[lang].gSet.replace('{time}', hh(h)).replace('{name}', sel.map(r => `${FLAG[r]} ${esc(NAMES[r][lang])}`).join(', ')).replace('{lang}', T[lang].lang), null, true);
    const M = await manifest(env), me = await tg(env, 'getMe', {});
    if (M) for (const r of sel) await post(env, M, chat.id, lang, r, me.ok ? me.result.username : '');
    return groupNotif(env, chat.id, lang);  // next: what else to send here (hourly, weeks, mountains, air) — or everything at once
  }
  if (kind === 'Y' || kind === 'Z') {  // cities of a country: Y list, Z:lang:id:index one city
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, ...(kind === 'Z' ? { text: ({ uz: '⏳ Tayyorlanmoqda…', ru: '⏳ Готовлю…', en: '⏳ Preparing…' })[lang] || '⏳' } : {}) });
    const [, , rid, ci] = cb.data.split(':'), C = await cities(env, rid, lang);
    if (!C || !C.cities.length) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].none });
    if (kind === 'Y' && chat.type === 'private') return cityPicker(env, chat.id, lang, rid);
    if (kind === 'Y') {
      const rows = []; C.cities.forEach((c, i) => { if (i % 3 === 0) rows.push([]); rows[rows.length - 1].push({ text: c.name, callback_data: `Z:${lang}:${rid}:${i}` }); });
      rows.push([{ text: T[lang].back, callback_data: `C:${lang}:${rid}` }]);
      return say(env, cb, { chat_id: chat.id, text: `${FLAG[rid]} <b>${NAMES[rid][lang]}</b> · ${T[lang].cPick}`, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
    }
    const c = C.cities[+ci]; if (!c) return;
    const kb = chat.type === 'private' ? { inline_keyboard: [[liveBtn(env, lang, rid, chat.id, true)]] } : { inline_keyboard: [[{ text: T[lang].cities, callback_data: `Y:${lang}:${rid}` }, { text: T[lang].back, callback_data: `C:${lang}:${rid}` }]] };
    const text = forecastText({ days: c.days, off: C.off, city: c.name }, lang, NAMES[rid][lang], rid, { more: c.video ? 4 : 5, limit: c.video ? 1024 : 4000 });
    if (!text) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].none, reply_markup: kb });
    if (c.video) {  // the precipitation video with this city's timeline (Uzbekistan and Kazakhstan)
      await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
      const url = `${base(env)}/prob/${c.video}?v=${fresh()}`;
      let r = await tg(env, 'sendVideo', { chat_id: chat.id, video: url, caption: text, parse_mode: 'HTML', supports_streaming: true, reply_markup: kb });
      if (!r.ok) {
        const f = await fetch(url);
        if (f.ok) {
          const fd = new FormData();
          fd.append('chat_id', String(chat.id)); fd.append('caption', sig(text)); fd.append('parse_mode', 'HTML'); fd.append('supports_streaming', 'true');
          fd.append('reply_markup', JSON.stringify(vertKb(kb))); fd.append('video', new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), c.video);
          r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json();
        }
      }
      if (r.ok) return;
    }
    return tg(env, 'sendMessage', { chat_id: chat.id, text, parse_mode: 'HTML', reply_markup: kb });
  }
  await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, ...(['T', 'V', 'DC', 'Q', 'O', 'OP', 'OA'].includes(kind) ? { text: ({ uz: '⏳ Tayyorlanmoqda…', ru: '⏳ Готовлю…', en: '⏳ Preparing…' })[lang] || '⏳' } : {}) });
  if (chat.type === 'private') await saveUser(env, chat.id, who(cb.from));
  if (kind === 'S') {  // first language choice after /start: the guide, then the countries
    await saveUser(env, chat.id, { lang });
    if (String(chat.id) === (await kv(env, 'admin'))) { await tg(env, 'sendMessage', { chat_id: chat.id, text: HELP[lang], parse_mode: 'HTML', reply_markup: helpKb(lang) }); return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].pick, reply_markup: countryRk(lang) }); }
    return proceed(env, chat.id, cb.from, lang);
  }
  if (kind === 'AC' && chat.type === 'private' && String(chat.id) === (await kv(env, 'admin'))) return sendChanges(env, chat.id);
  if (kind === 'AD' && chat.type === 'private' && String(chat.id) === (await kv(env, 'admin'))) return sendDynamics(env, chat.id, +(id || 14));
  if ((kind === 'AU' || kind === 'AY') && chat.type === 'private') return privateMsg({ chat, from: cb.from, message_id: cb.message.message_id, text: kind === 'AU' ? '/users' : '/yt' }, env);
  if (kind === 'EV') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: ({ uz: '⏳ Video yuklanmoqda…', ru: '⏳ Загружаю видео…', en: '⏳ Loading the video…' })[lang] || '⏳' }); return sendEv(env, chat.id, lang, id); }
  if (kind === 'O') return tg(env, 'sendMessage', { chat_id: chat.id, text: (WKX[lang] || WKX.ru).pick, reply_markup: weeksKb(lang) });  // the old 📅 maps: now the weeks videos
  if (kind === 'OP') return tg(env, 'sendMessage', { chat_id: chat.id, text: (WKX[lang] || WKX.ru).pick, reply_markup: weeksKb(lang) });  // the old 📅 maps: now the weeks videos
  if (kind === 'CT') return sendCountries(env, chat.id, lang, id, +(cb.data.split(':')[3] || 0), cb.message && cb.message.message_id && cb.id !== '0' ? cb.message.message_id : null);
  if (kind === 'CY') return sendCountry(env, chat.id, lang, id);
  if (kind === 'CR' && NAMES[id]) { await saveUser(env, chat.id, { lang, region: id }); return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[id] || '🌍'} <b>${NAMES[id][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: replyKb(env, lang, id) }); }
  if (kind === 'WK' || kind === 'WV') return fdMenu(env, chat.id, lang);  // the weekly forecast was replaced by the forecast by decades
  if (kind === 'XM') return extraMenu(env, chat.id, lang);
  if (kind === 'MG') {  // the city meteograms (branch mgram): a city picker, then the city's 7-day video
    const L = lang === 'uz' ? 'uz' : 'ru';
    if (!id || id === 'list') { const rows = []; for (let i = 0; i < MGC.length; i += 2) rows.push(MGC.slice(i, i + 2).map(c => ({ text: `🏙 ${c[L === 'uz' ? 1 : 2]}`, callback_data: `MG:${L}:${c[0]}` })));
      return tg(env, 'sendMessage', { chat_id: chat.id, text: L === 'uz' ? '📈 <b>Meteogramma · 7 kun</b>\nShaharni tanlang:' : '📈 <b>Метеограмма · 7 дней</b>\nВыберите город:', parse_mode: 'HTML', reply_markup: { inline_keyboard: rows, pairs: true } }); }
    const c = MGC.find(x => x[0] === id); if (!c) return;
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    const F = JSON.parse((await kv(env, 'mgfid')) || '{}'), fid = F.fid && F.fid[L] && F.fid[L][id];
    let video = fid; if (!video) { const b = await ghApi(env, 'branches/mgram').then(r => r.ok ? r.json() : null).catch(() => null); if (!b || !b.commit) return tg(env, 'sendMessage', { chat_id: chat.id, text: L === 'uz' ? 'Hozircha tayyor emas.' : 'Пока не готово.' }); video = `https://raw.githubusercontent.com/${REPO}/${b.commit.sha}/mg_${id}_${L}.mp4`; }
    return tg(env, 'sendVideo', { chat_id: chat.id, video, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML',
      caption: L === 'uz' ? `📈 <b>${c[1]}: 7 kun soatma-soat</b>\nHarorat, shamol, bulutlar, bosim va yog‘in — har 3 soat.` : `📈 <b>${c[2]}: 7 дней по часам</b>\nТемпература, ветер, облака, давление и осадки — каждые 3 часа.`,
      reply_markup: { inline_keyboard: [[{ text: L === 'uz' ? '📈 Boshqa shahar' : '📈 Другой город', callback_data: `MG:${L}:list` }]] } });
  }
  if (kind === 'XV' && XVN_ALL.includes(id)) return sendExtra(env, chat.id, lang, id);
  if (kind === 'ST' || kind === 'SV') {  // the satellite was removed (18.12.2026): old buttons say so
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: { ru: 'Раздел «Спутник» убран.', uz: '«Sun’iy yo‘ldosh» bo‘limi olib tashlandi.', en: 'The satellite section was removed.' }[lang] || 'Removed', show_alert: true }).catch(() => {}); return;
  }
  if (kind === 'ST_OLD') {  // the satellite in true colour: the latest clear pass as a picture, the last two days' passes as a video (tools/sat_true.py)
    const L = lang === 'uz' ? 'uz' : 'ru', v = Math.floor(Date.now() / 600e3), cap = `🛰 ${FLAG.UZ} <b>${NAMES.UZ[lang]}</b> · ${(VHX[lang] || VHX.ru).sat}`;
    const sb = await ghApi(env, 'branches/sattrue').then(r => r.ok ? r.json() : null).catch(() => null), ssha = sb && sb.commit && sb.commit.sha;  // the newest video, not a cached one
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_photo' });
    const sbase = ssha ? `https://raw.githubusercontent.com/${REPO}/${ssha}` : `${EVRAW}/sattrue`, sq = ssha ? '' : `?v=${v}`;
    // say honestly what the picture is: the day's true-colour pass (with its date and hour) or, at night, the clouds now in infrared
    const meta = await fetch(`${sbase}/meta.json${sq}`).then(r => r.ok ? r.json() : null).catch(() => null), pic = meta && meta.pic;
    const SPX = { ru: { live: '☁️ Облака сейчас — Meteosat, инфракрасный снимок (виден и ночью) · {t} · новый каждые 40 минут', pass: '📸 Снимок {d}, около {h}:00 по Ташкенту — {s} · ночью здесь облака в инфракрасном' },
      uz: { live: '☁️ Hozirgi bulutlar — Meteosat, infraqizil surat (kechasi ham ko‘rinadi) · {t} · har 40 daqiqada yangisi', pass: '📸 Surat {d}, taxminan {h}:00 Toshkent vaqti — {s} · kechasi bu yerda infraqizil bulutlar' },
      en: { live: '☁️ Clouds now — Meteosat infrared (works at night) · {t} · new every 40 minutes', pass: '📸 Picture of {d}, about {h}:00 Tashkent time — {s} · at night: infrared clouds here' } }[lang] || null;
    const X2 = SPX || { live: '', pass: '' }, dm = x => `${x.slice(8, 10)}.${x.slice(5, 7)}`;
    const cap2 = cap + (pic && pic.k === 'live' ? `\n${X2.live.replace('{t}', `${dm(pic.t)} ${pic.t.slice(11, 16)}`)}` : pic && pic.k === 'pass' ? `\n${X2.pass.replace('{d}', dm(pic.d)).replace('{h}', String(pic.h).padStart(2, '0')).replace('{s}', pic.s)}` : '');
    await tg(env, 'sendPhoto', { chat_id: chat.id, photo: `${sbase}/sattrue_${L}.jpg${sq}`, caption: cap2, parse_mode: 'HTML' });
    return tg(env, 'sendVideo', { chat_id: chat.id, video: `${sbase}/sattrue_${L}.mp4${sq}`, supports_streaming: true, width: 1920, height: 1080 }); }
  if (kind === 'RF') return sendInvite(env, chat.id, lang);
  if (kind === 'RT') return tg(env, 'sendMessage', { chat_id: chat.id, parse_mode: 'HTML', text: (RTX[lang] || RTX.ru).ask });
  if (kind === 'US') return sendUstory(env, chat.id, lang);
  if (kind === 'UR') return sendUregion(env, chat.id, lang, +cb.data.split(':')[3]);
  if (kind === 'NOOP') return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
  if (kind === 'FX' && (id === 'v' || id === 'p')) return fxMenu(env, chat.id, lang, id);
  if (kind === 'FH') return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: (FXH[lang] || FXH.ru).gone, show_alert: true });  // an old button under an old message
  if (kind === 'VM' && NAMES[id]) return videoMenu(env, chat.id, lang, id, await getUser(env, chat.id));
  if (kind === 'VP' && NAMES[id]) return videoHub(env, chat.id, lang, id, null);
  if (kind === 'AQV') return sendAir(env, chat.id, lang, 'UZ');
  if (kind === 'RV') return sendRisk(env, chat.id, lang, true);
  if (kind === 'CAM') return sendCam(env, chat.id, lang);
  if (kind === 'FG') return sendFog(env, chat.id, lang, NAMES[id] ? id : 'UZ', false);
  if (kind === 'CV' && NAMES[id]) {  // the 15-day clouds-and-precipitation video
    const L = lang === 'uz' ? 'uz' : 'ru', url = await vidUrl(id, L, '_c'), X = VMX[lang] || VMX.ru;
    if (!url) return tg(env, 'sendMessage', { chat_id: chat.id, text: lang === 'uz' ? 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.' : lang === 'en' ? 'The video is being made, try again a little later.' : 'Видео готовится, попробуйте чуть позже.' });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendVideo', { chat_id: chat.id, video: `${url}?v=${Math.floor(Date.now() / 1800e3)}`, caption: `☁️ ${FLAG[id] || ''} <b>${NAMES[id][lang]}</b> · ${X.ccap}`, parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080 });
  }
  if (kind === 'WM' || kind === 'UM') {  // the mountains of Uzbekistan only (an old «WM» button of the world's mountains opens the same video), 7 days
    const pf = 'um';  // 7 days (branch wmtn)
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
    const b = await ghApi(env, 'branches/wmtn').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
    const url = sha && `https://raw.githubusercontent.com/${REPO}/${sha}/${pf}_${lang}.mp4`;
    if (!url || !(await fetch(url, { method: 'HEAD' }).then(r => r.ok).catch(() => false))) return tg(env, 'sendMessage', { chat_id: chat.id, text: { uz: 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.', ru: 'Видео готовится, попробуйте чуть позже.', en: 'The video is being made, try again a little later.' }[lang] || 'The video is being made, try again a little later.' });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendVideo', { chat_id: chat.id, video: url, supports_streaming: true, width: 1920, height: 1080, caption: true ? { uz: '🏔 <b>O‘zbekiston tog‘lari</b> · 7 kun\nCho‘qqidagi harorat va yangi qor: Chimyon, Amirsoy, Beldersoy, Qamchiq, Zomin, Hazrati Sulton, Boysun va boshqalar.', ru: '🏔 <b>Горы Узбекистана</b> · 7 дней\nТемпература и свежий снег: Чимган, Амирсой, Бельдерсай, Камчик, Зомин, Хазрет-Султан, Байсун и другие.', en: '🏔 <b>Mountains of Uzbekistan</b> · 7 days\nTemperature and fresh snow: Chimgan, Amirsoy, Beldersay, Kamchik, Zomin, Khazret Sultan, Boysun and more.' }[lang] : { uz: '🏔 <b>Dunyo tog‘lari</b> · 7 kun\nCho‘qqidagi harorat va yangi qor: Alp, Kavkaz, Tyan-Shan, Himolay, Andlar, Qoyali tog‘lar va boshqalar.', ru: '🏔 <b>Горы мира</b> · 7 дней\nТемпература на вершине и свежий снег: Альпы, Кавказ, Тянь-Шань, Гималаи, Анды, Скалистые горы и другие.', en: '🏔 <b>Mountains of the world</b> · 7 days\nSummit temperature and fresh snow: the Alps, the Caucasus, the Tian Shan, the Himalaya, the Andes, the Rockies and more.' }[lang], parse_mode: 'HTML' });
  }
  if (kind === 'GM') {  // the mountains video again, as a GIF (the same mp4 as an animation: plays by itself, muted)
    await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
    const b = await ghApi(env, 'branches/wmtn').then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha, pf = id === 'um' ? 'um' : 'wm';
    const url = sha && `https://raw.githubusercontent.com/${REPO}/${sha}/${pf}_${lang}.mp4`;
    if (!url) return tg(env, 'sendMessage', { chat_id: chat.id, text: { uz: 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.', ru: 'Видео готовится, попробуйте чуть позже.', en: 'The video is being made, try again a little later.' }[lang] || 'The video is being made, try again a little later.' });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendAnimation', { chat_id: chat.id, animation: url, width: 1920, height: 1080, caption: pf === 'um' ? '🎞 <b>' + ({ uz: 'O‘zbekiston tog‘lari', ru: 'Горы Узбекистана', en: 'Mountains of Uzbekistan' }[lang] || 'Mountains of Uzbekistan') + '</b> · GIF' : '🎞 <b>' + ({ uz: 'Dunyo tog‘lari', ru: 'Горы мира', en: 'Mountains of the world' }[lang] || 'Mountains of the world') + '</b> · GIF', parse_mode: 'HTML' });
  }
  if (kind === 'GF' && NAMES[id]) {  // the videos as GIFs: Telegram plays an animation by itself, muted, in a loop
    const L = lang === 'uz' ? 'uz' : 'ru', t = cb.data.split(':')[3], X = VHX[lang] || VHX.ru;
    const nm = { uz: { p: '🌧 Yog‘in', t: '🌡 Harorat', c: '☁️ Bulut va momaqaldiroq' }, ru: { p: '🌧 Осадки', t: '🌡 Температура', c: '☁️ Тучи и грозы' }, en: { p: '🌧 Precipitation', t: '🌡 Temperature', c: '☁️ Clouds' } }[lang] || {};
    if (!t) return tg(env, 'sendMessage', { chat_id: chat.id, text: { uz: '🎞 <b>GIF</b> · qaysi videoni yuboray?', ru: '🎞 <b>GIF</b> · какое видео прислать?', en: '🎞 <b>GIF</b> · which video?' }[lang] || '🎞 GIF', parse_mode: 'HTML',
      reply_markup: { inline_keyboard: ['p', 't', 'c'].map(k => [{ text: `${nm[k]} · 15 ${lang === 'uz' ? 'kun' : lang === 'en' ? 'days' : 'дней'}`, callback_data: `GF:${lang}:${id}:${k}` }]) } });
    const url0 = await vidUrl(id, L, t === 't' ? '_t' : t === 'c' ? '_c' : '');
    if (!url0) return tg(env, 'sendMessage', { chat_id: chat.id, text: lang === 'uz' ? 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.' : lang === 'en' ? 'The video is being made, try again a little later.' : 'Видео готовится, попробуйте позже.' });
    const gu = url0.replace(/\.mp4$/, '_g.mp4'), url = (await head(gu)) ? gu : url0;  // the copy without the (silent) audio track: only that one Telegram plays as a real GIF
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendAnimation', { chat_id: chat.id, animation: `${url}?v=${Math.floor(Date.now() / 1800e3)}`, caption: `🎞 ${FLAG[id] || ''} <b>${NAMES[id][lang]}</b> · ${nm[t] || ''}`, parse_mode: 'HTML', width: 1920, height: 1080 });
  }
  if (kind === 'TV' && NAMES[id]) {  // the 15-day temperature video of the place's country or continent
    const L = lang === 'uz' ? 'uz' : 'ru', url = await vidUrl(id, L, '_t'), X = VHX[lang] || VHX.ru;
    if (!url) return tg(env, 'sendMessage', { chat_id: chat.id, text: lang === 'uz' ? 'Video tayyorlanmoqda, birozdan keyin qayta urinib ko‘ring.' : lang === 'en' ? 'The video is being made, try again a little later.' : 'Видео готовится, попробуйте чуть позже.' });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendVideo', { chat_id: chat.id, video: `${url}?v=${Math.floor(Date.now() / 1800e3)}`, caption: `🌡 ${FLAG[id] || ''} <b>${NAMES[id][lang]}</b> · ${X.tcap}`, parse_mode: 'HTML', supports_streaming: true, width: 1920, height: 1080 });
  }
  if (kind === 'PH') { const [, , la, lo] = cb.data.split(':'); await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_photo' }); return pointForecast(env, chat.id, lang, +la, +lo, await nearestPlace(env, +la, +lo, 25), null, 'photo'); }
  if (kind === 'H7') { const [, , la, lo] = cb.data.split(':'); return cityVideo72(env, chat.id, lang, +la, +lo); }
  if (kind === 'PV') { const [, , la, lo] = cb.data.split(':'); return placeVideo(env, chat.id, lang, +la, +lo); }
  if (kind === 'OA') return tg(env, 'sendMessage', { chat_id: chat.id, text: (WKX[lang] || WKX.ru).pick, reply_markup: weeksKb(lang) });  // the old 📅 maps: now the weeks videos
  if (kind === 'MP') return sendMountainText(env, chat.id, lang, id);
  if (kind === 'RG' && ADM.has(id)) return sendRegions(env, chat.id, lang, id);
  if (kind === 'RR') return sendRoad(env, chat.id, lang);
  if (kind === 'AX' && ADM.has(id)) { const A = await adminData(env, id); if (A) return tg(env, 'sendPhoto', { chat_id: chat.id, photo: regPhoto(env, A, lang, id, 1), caption: `${FLAG[id]} ${NAMES[id][lang]} · ${(RGX[lang] || RGX.ru).title} · ${(RGX[lang] || RGX.ru).tomorrow}` }); }
  if (kind === 'RX') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return id === 'p' || id === 't' ? radarSend(env, chat.id, lang, id) : radarMenu(env, chat.id, lang); }
  if (kind === 'FV') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); const [, , key, k, m] = cb.data.split(':'); return fdMedia(env, chat.id, lang, key, k, m); }
  if (kind === 'DQ') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); return dvidSend(env, chat.id, lang); }  // DV is the dynamics videos (weeks/month)
  if (kind === 'TU') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); return tourSend(env, chat.id, lang, cb.data.split(':')[2]); }
  if (kind === 'RW') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); const [, , ar, wh] = cb.data.split(':'); return radar72Send(env, chat.id, lang, ar, wh); }
  if (kind === 'GB') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); return globeSend(env, chat.id, lang, cb.data.split(':')[2] === 'v'); }  // GL is the group language setting
  if (kind === 'UD') return tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: lang === 'uz' ? 'Bu bo‘lim olib tashlandi.' : 'Этот раздел убран.', show_alert: true }).catch(() => {});
  if (kind === 'RH') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); return radarHub(env, chat.id, lang); }
  if (kind === 'R7') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); return id && id !== 'menu' ? r7Send(env, chat.id, lang, id) : r7Menu(env, chat.id, lang); }
  if (kind === 'FD') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); const [, , key, rid] = cb.data.split(':'); return key ? fdSend(env, chat.id, lang, key, rid) : fdMenu(env, chat.id, lang); }
  if (kind === 'RA') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }); return id && id !== lang ? raSend(env, chat.id, lang, id) : raMenu(env, chat.id, lang); }
  if (kind === 'WQ') return watchAsk(env, chat.id, lang, true);
  if ((kind === 'TJ' || kind === 'MV' || kind === 'AV') && TRJ.has(id)) { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id, text: { uz: 'Bu bo‘lim olib tashlandi.', ru: 'Этот раздел убран.', en: 'This section is gone.' }[lang] || 'Этот раздел убран.', show_alert: true }).catch(() => {}); return; }   // 21.12.2026: the moisture films are removed  // 🧭 was replaced by «where the moisture comes from»
  if (kind === 'MV' && TRJ.has(id)) return sendMoist15(env, chat.id, lang, id);
  if (kind === 'DV') return id === 'xlsx' || id === 'pdf' ? sendDynXlsx(env, chat.id, lang, id) : sendDynVideo(env, chat.id, lang, id === 'weeks' ? 'weeks' : 'month');
  if (kind === 'SV' && TRJ.has(id)) return sendSat(env, chat.id, lang, id, 'clouds');  // one video: clouds and rain together (old "rain" buttons get it too)
  if (kind === 'AV' && TRJ.has(id)) {  // how much rain and snow falls (prob/moisture.py accum_video)
    const X = TJX[lang] || TJX.ru, url = `${base(env)}/prob/hr/${id}_accum_${lang === 'en' ? 'ru' : lang}.mp4`;
    if (!(await fetch(url, { method: 'HEAD' }).then(r => r.ok).catch(() => false))) return tg(env, 'sendMessage', { chat_id: chat.id, text: X.m15none });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    return tg(env, 'sendVideo', { chat_id: chat.id, video: `${url}?v=${fresh()}`, caption: `💧 ${FLAG[id]} ${NAMES[id][lang]} · ${X.accCap}`, supports_streaming: true });
  }
  if (kind === 'RX' && ADM.has(id)) {  // one district: the full forecast at its centre, named "district, region"
    const A = await adminData(env, id), d = A && A.adm2[+cb.data.split(':')[3]];
    if (d) { const r = A.adm1.find(a => a.id === d.p), nm = l => `${d.name[l] || d.name.ru}${r ? ', ' + (r.name[l] || r.name.ru) : ''}`;
      return pointForecast(env, chat.id, lang, d.c[1], d.c[0], [nm('ru'), nm('uz'), d.name.en || nm('ru'), nm('ru'), id, d.c[1], d.c[0], 0, 0]); } }
  if (kind === 'AT' && ADM.has(id)) { const A = await adminData(env, id); if (A) return tg(env, 'sendPhoto', { chat_id: chat.id, photo: regPhotoT(env, A, lang, id, 0), caption: regionsCaptionT(A, lang, id), parse_mode: 'HTML' }); }
  if (kind === 'RB' && ADM.has(id)) { const A = await adminData(env, id); if (A) { if (cb.message.photo) { const k = regionsKb(A, lang, id, cb.data.split(':')[3], undefined, [[{ text: ({ ru: '🗺 Карта на завтра', uz: '🗺 Ertangi xarita', en: '🗺 Tomorrow’s map' })[lang] || '🗺 Карта на завтра', callback_data: `AX:${lang}:${id}` }], [{ text: TBTN[lang] || TBTN.ru, callback_data: `AT:${lang}:${id}` }]]); return tg(env, 'editMessageCaption', { chat_id: chat.id, message_id: cb.message.message_id, caption: regionsCaption(A, lang, id), parse_mode: 'HTML', reply_markup: k }); } return tg(env, 'editMessageText', { ...regionsList(A, lang, id, chat.id, cb.data.split(':')[3]), message_id: cb.message.message_id }); } }
  if (kind === 'RK') { await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id }).catch(() => {}); const u = chat.id > 0 ? await getUser(env, chat.id) : null; return subMenu(env, chat.id, lang, id, id === 'UZ' ? 'uzb' : 'fc', u); }
  if (kind === 'RZ' && ADM.has(id)) { const A = await adminData(env, id); if (A) return tg(env, 'editMessageReplyMarkup', { chat_id: chat.id, message_id: cb.message.message_id, reply_markup: regionsKb(A, lang, id, undefined, cb.data.split(':')[3]) }); }
  if (kind === 'RD' && ADM.has(id)) return sendDistricts(env, chat.id, lang, id, +cb.data.split(':')[3], cb.message.message_id, !!cb.message.photo);
  if (chat.type !== 'private' && ['NS', 'NT', 'NO', 'MS', 'WS', 'WA', 'WX'].includes(kind) && !(await isAdmin(env, chat, cb.from)))
    return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].gAdm });
  if (kind === 'WS') { if (await mtnSub(env, chat.id)) await env.DB.prepare('DELETE FROM mtn WHERE chat_id = ?1').bind(chat.id).run(); else await env.DB.prepare('INSERT OR REPLACE INTO mtn (chat_id, lang, ver, added) VALUES (?1, ?2, ?3, ?4)').bind(chat.id, lang, (await kv(env, 'mtn_ver')) || '', new Date().toISOString()).run(); return groupNotif(env, chat.id, lang, cb.message.message_id); }
  if (kind === 'WA' || kind === 'WX') { await groupAll(env, chat.id, lang, kind === 'WA'); const G = GNX[lang] || GNX.ru, s0 = await sub(env, chat.id);
    return groupNotif(env, chat.id, lang, cb.message.message_id, kind === 'WA' ? G.allOn.replace('{h}', hh(s0 && s0.post_hour != null ? s0.post_hour : POST_HOUR)) : G.offAll); }
  if (kind === 'NS' && NSEC.includes(id)) return notifAsk(env, chat.id, lang, id);
  if (kind === 'NT' && NSEC.includes(id)) return notifSet(env, chat.id, lang, id, +cb.data.split(':')[3], cb.message.message_id);
  if (kind === 'NO' && NSEC.includes(id)) { await env.DB.prepare('DELETE FROM notif WHERE chat_id = ?1 AND sec = ?2').bind(chat.id, id).run(); if (chat.id < 0) { await tg(env, 'deleteMessage', { chat_id: chat.id, message_id: cb.message.message_id }); return groupNotif(env, chat.id, lang); } return tg(env, 'editMessageText', { chat_id: chat.id, message_id: cb.message.message_id, text: (NX_[lang] || NX_.ru).offT.replace('{s}', secName(id, lang)) }); }
  if (kind === 'MA') return sendMountainText(env, chat.id, lang, null);
  if (kind === 'MT') return sendMountains(env, chat.id, lang);
  if (kind === 'MS') {  // the snow signal on / off: the button under the mountains message changes with it
    const X = MTX[lang] || MTX.ru, cur = await mtnSub(env, chat.id);
    if (cur) await env.DB.prepare('DELETE FROM mtn WHERE chat_id = ?1').bind(chat.id).run();
    else await env.DB.prepare('INSERT OR REPLACE INTO mtn (chat_id, lang, ver, added) VALUES (?1, ?2, ?3, ?4)').bind(chat.id, lang, (await kv(env, 'mtn_ver')) || '', new Date().toISOString()).run();
    const old = cb.message.reply_markup && cb.message.reply_markup.inline_keyboard;  // keep the place buttons, flip only the signal button
    const kb = old ? old.map(row => row.map(x => x.callback_data && x.callback_data.startsWith('MS:') ? { text: cur ? X.sub : X.unsub, callback_data: `MS:${lang}`, ...(cur ? { style: 'success' } : {}) } : x)) : [[{ text: cur ? X.sub : X.unsub, callback_data: `MS:${lang}` }]];
    await tg(env, 'editMessageReplyMarkup', { chat_id: chat.id, message_id: cb.message.message_id, reply_markup: { inline_keyboard: kb } });
    return tg(env, 'sendMessage', { chat_id: chat.id, text: cur ? X.off : X.on });
  }
  if (kind === 'Q') { const [, , la, lo] = cb.data.split(':'); return pointForecast(env, chat.id, lang, +la, +lo, await nearestPlace(env, +la, +lo, 5)); }
  if (kind === 'DC') {  // 15 days for one city of the country list: the same numbers as its video, and the video under it
    const [, , rid, ci] = cb.data.split(':'), C = (await cities(env, rid, lang)) || (await cities(env, rid, 'ru')), c = C && C.cities[+ci];
    if (!c || c.lat == null) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].none });
    return pointForecast(env, chat.id, lang, c.lat, c.lon, (await nearestPlace(env, c.lat, c.lon, 8)) || [c.name, c.name, c.en, c.name, rid, c.lat, c.lon, 0, 0], replyKb(env, lang, rid));
  }
  if (kind === 'H') return tg(env, 'sendMessage', { chat_id: chat.id, text: HELP[lang], parse_mode: 'HTML', reply_markup: helpKb(lang) });
  if (kind === 'KT') {  // a button that used to be a text key of the keyboard: the same path as typing that text
    const label = cb.data.split(':').slice(2).join(':');
    return handle0({ message: { message_id: cb.message.message_id, from: cb.from, chat: cb.message.chat, date: Math.floor(Date.now() / 1000), text: label } }, env);
  }
  if (kind === 'MM') {  // a button of the main menu: the same path as the old text button
    const M = RKM[lang] || RKM.ru, X = RKS[lang] || RKS.ru, label = M[id] || X[id];
    if (!label) return;
    return handle0({ message: { message_id: cb.message.message_id, from: cb.from, chat: cb.message.chat, date: Math.floor(Date.now() / 1000), text: label } }, env);
  }
  if (kind === 'HM') {  // the main menu: the country chosen last time (or Uzbekistan)
    const uu = await getUser(env, chat.id), rid = uu && NAMES[uu.region] ? uu.region : 'UZ';
    return say(env, cb, { chat_id: chat.id, text: `${FLAG[rid]} <b>${NAMES[rid][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: menuKb(env, lang, rid) });
  }
  if (kind === 'RS') { const X = HK[lang] || HK.ru; return say(env, cb, { chat_id: chat.id, text: X.ask, reply_markup: { inline_keyboard: [[{ text: X.yes, callback_data: `RSY:${lang}`, style: 'danger' }, { text: X.no, callback_data: `HM:${lang}` }]] } }); }
  if (kind === 'RSY') {  // reset: forget the country, the place and the private daily subscription; start again from the language
    await env.DB.prepare('UPDATE users SET region = NULL, place = NULL, mode = NULL WHERE chat_id = ?1').bind(chat.id).run();
    if (chat.type === 'private') await env.DB.prepare('DELETE FROM subs WHERE chat_id = ?1').bind(chat.id).run();
    return say(env, cb, { chat_id: chat.id, text: (HK[lang] || HK.ru).done, reply_markup: langKb('S') });
  }
  if (kind === 'LQ') return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].locAsk, reply_markup: locOnce(lang) });
  if (kind === 'P') return sendGuide(env, chat.id, lang);
  if (kind === 'M') { await saveUser(env, chat.id, { lang, mode: 'contact' }); return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].admAsk }); }
  if (kind === 'LS') {  // the language from the settings: saved at once, the menu in the new language, the country and place kept
    await saveUser(env, chat.id, { lang }); const uu = await getUser(env, chat.id), rr = uu && NAMES[uu.region] ? uu.region : 'UZ';
    return tg(env, 'sendMessage', { chat_id: chat.id, text: { ru: '✅ Язык: русский', uz: '✅ Til: o‘zbekcha', en: '✅ Language: English' }[lang] + `\n${FLAG[rr] || ''} ${NAMES[rr][lang]} · ${T[lang].menu}`, reply_markup: replyKb(env, lang, rr) });
  }
  if (kind === 'L') await saveUser(env, chat.id, { lang });
  if (kind === 'C') await saveUser(env, chat.id, { lang, region: id });
  if (kind === 'B' || kind === 'BH' || kind === 'BX') {  // personal daily forecast in the private chat
    const cur = await sub(env, chat.id), nm = `${FLAG[id] || ''} ${NAMES[id] ? NAMES[id][lang] : ''}`;
    if (kind === 'BX') { await env.DB.prepare('DELETE FROM subs WHERE chat_id = ?1').bind(chat.id).run(); return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].subOff }); }
    if (kind === 'B') {
      const kb = timeKb(lang, cur && regionsOf(cur)[0] === id ? cur.post_hour ?? POST_HOUR : -1);
      kb.inline_keyboard.forEach(row => row.forEach(b => { b.callback_data = `BH:${lang}:${id}:${b.callback_data.split(':')[2]}`; }));
      if (cur) kb.inline_keyboard.push([{ text: T[lang].unsub, callback_data: `BX:${lang}:${id}` }]);
      return say(env, cb, { chat_id: chat.id, text: T[lang].subAsk.replace('{name}', nm), reply_markup: kb });
    }
    const h = +cb.data.split(':')[3];
    await saveSub(env, chat, [id], lang, todayTZ(), h);
    return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].subOk.replace('{time}', hh(h)).replace('{name}', nm), reply_markup: menuKb(env, lang, id) });
  }
  if (kind === 'L') return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].pick, reply_markup: countryRk(lang, (await getUser(env, chat.id) || {}).region) });
  if (kind === 'C') return say(env, cb, { chat_id: chat.id, text: `${FLAG[id]} <b>${NAMES[id][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: menuKb(env, lang, id) });
  if (kind === 'T') return sendHourly(env, chat.id, lang, id);
  const M = await manifest(env);
  const items = M ? M.items.filter(i => i.region === id && i.lang === lang) : [];
  if (!items.length) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].none });
  const days = items.find(i => i.product === 'days');
  if (kind === 'D') return cityPicker(env, chat.id, lang, id);
  if (kind === 'D_old') {  // 15 days: first choose where — a city of this country, my place, or any town in the world by name
    const C = (await cities(env, id, lang)) || (await cities(env, id, 'ru'));
    const uu = await getUser(env, chat.id), pl = uu && uu.place ? JSON.parse(uu.place) : null, near = pl ? await nearestPlace(env, pl[0], pl[1], 40) : null;
    const rows = [];
    if (pl) rows.push([{ text: `📍 ${near ? pname(near, lang) : DK[lang].mine}`, callback_data: `Q:${lang}:${(+pl[0]).toFixed(3)}:${(+pl[1]).toFixed(3)}`, style: 'success' }]);
    (C ? C.cities.slice(0, 21) : []).forEach((c, i) => { if (c.lat == null) return; if (!rows.length || rows[rows.length - 1].length === 3 || (pl && rows.length === 1)) rows.push([]); rows[rows.length - 1].push({ text: c.name, callback_data: `DC:${lang}:${id}:${i}` }); });
    rows.push([{ text: DK[lang].loc, callback_data: `LQ:${lang}` }, { text: DK[lang].other, callback_data: `L:${lang}` }]);
    rows.push([{ text: T[lang].back, callback_data: `C:${lang}:${id}` }, { text: (HK[lang] || HK.ru).home, callback_data: `HM:${lang}` }]);
    if (rows.length <= 2 && !C) return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[id]} <b>${NAMES[id][lang]}</b>\n\n${allDays(days, lang)}`, parse_mode: 'HTML', reply_markup: menuKb(env, lang, id) });
    return say(env, cb, { chat_id: chat.id, text: `${FLAG[id]} <b>${NAMES[id][lang]}</b> · ${DK[lang].ask}`, parse_mode: 'HTML', reply_markup: { inline_keyboard: rows } });
  }
  if (kind === 'V') {
    let vids = ['prob', 'temp', 'cloud', 'wind'].map(p => items.find(i => (i.product || 'prob') === p)).filter(Boolean);
    if (!vids.length) vids = ['prob', 'temp', 'cloud', 'wind'].map(p => M.items.find(i => i.region === id && i.lang === 'ru' && (i.product || 'prob') === p)).filter(Boolean);
    const nv = await newVids(id, lang);  // the new look first: chance of precipitation, temperature, clouds
    const media = nv.length ? nv.map(u => ({ type: 'video', media: `${u}?v=${Math.floor(Date.now() / 1800e3)}`, supports_streaming: true })) : vids.map(v => ({ type: 'video', media: `${base(env)}/prob/${v.video}?v=${fresh()}`, supports_streaming: true }));
    media[0].caption = forecastText(days, lang, NAMES[id][lang], id, { more: 3, limit: 860 }) || `${NAMES[id][lang]} · ${T[lang].d15}`;
    media[0].parse_mode = 'HTML';
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    let r = await tg(env, 'sendMediaGroup', { chat_id: chat.id, media });
    // Telegram could not take them by link: the two lightest ones (uploading from here breaks on big files)
    if (!r.ok) { console.log('album', chat.id, id, r.description); const m2 = media.slice(-2); m2[0] = { ...m2[0], caption: media[0].caption, parse_mode: 'HTML' }; r = await tg(env, 'sendMediaGroup', { chat_id: chat.id, media: m2 }); }
    if (!r.ok) await tg(env, 'sendMessage', { chat_id: chat.id, text: `${T[lang].none}\n(${r.description || r.error_code || '?'})` });
    return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].menu, reply_markup: menuKb(env, lang, id) });
  }
}

/* ---------- private chat: commands, guide and messages to the bot's admin ---------- */
async function privateMsg(msg, env) {
  const chat = msg.chat, text = msg.text || '', cmd = (text.trim().match(/^\/(\w+)(@\w+)?/) || [])[1];
  const u = await getUser(env, chat.id), lang = (u && T[u.lang] && u.lang) || (/^ru/.test(msg.from && msg.from.language_code || '') ? 'ru' : /^uz/.test(msg.from && msg.from.language_code || '') || !(msg.from && msg.from.language_code) ? 'uz' : 'en');
  await refCapture(env, msg, u);
  await saveUser(env, chat.id, who(msg.from));
  { const dl = text.trim().match(/^\/start(?:@\w+)?\s+map_(uz|ru|en)$/);  // came from a button under a channel post: the regions' weather map right away, in that language
    if (dl) { const L = dl[1]; await saveUser(env, chat.id, { lang: L }); return sendRegions(env, chat.id, L, 'UZ'); } }
  { const dl = text.trim().match(/^\/start(?:@\w+)?\s+(ru|en)_([a-z0-9]{2,12})$/);  // «Русский» / «English» under a channel post: that language's text and video
    if (dl) { const [, L, k] = dl; let o = null; try { o = JSON.parse((await kv(env, `post_${L}_${k}`)) || 'null'); } catch (e) { o = null; }
      if (!o && L === 'en') { const t = await kv(env, `en_post_${k}`), vm = t && t.match(/^VID:(\S+)\n/); if (t) o = { t: vm ? t.slice(vm[0].length) : t, v: vm ? [vm[1]] : [] }; }
      if (!o) return tg(env, 'sendMessage', { chat_id: chat.id, text: L === 'ru' ? 'Русская версия этого поста пока недоступна.' : 'The English version of this post is not available yet.' });
      return sendLangPost(env, chat.id, o); } }
  { const dl = text.trim().match(/^\/start(?:@\w+)?\s+(now|air|mtn)_(uz|ru|en)$/);  // the morning post's buttons: my city's weather, air quality, the mountains
    if (dl) { const L = u && T[u.lang] ? u.lang : dl[2], label = dl[1] === 'now' ? (RKM[L] || RKM.ru).now : (RKL[L] || RKL.ru)[dl[1]];
      return handle0({ message: { ...msg, text: label } }, env); } }
  { const dl = text.trim().match(/^\/start(?:@\w+)?\s+(p15|mg)_(uz|ru|en)$/);  // the buttons under the channel's radar: the 15-day video / the regions' 7-day meteogram
    if (dl) {
      const L = dl[2] === 'ru' ? 'ru' : 'uz', isP = dl[1] === 'p15', b = await ghApi(env, `branches/${isP ? 'p15' : 'mgram'}`).then(r => r.ok ? r.json() : null).catch(() => null), sha = b && b.commit && b.commit.sha;
      if (!sha) return tg(env, 'sendMessage', { chat_id: chat.id, text: L === 'uz' ? 'Hozircha tayyor emas.' : 'Пока не готово.' });
      await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
      return tg(env, 'sendVideo', { chat_id: chat.id, video: `https://raw.githubusercontent.com/${REPO}/${sha}/${isP ? 'p15_uz.mp4' : `mg_all_${L}.mp4`}`, supports_streaming: true, width: 1920, height: 1080, parse_mode: 'HTML',
        caption: isP ? (L === 'uz' ? '🎬 <b>O‘zbekiston · 15 kun · 3 soatlik qadam</b>' : '🎬 <b>Узбекистан · 15 дней · шаг 3 часа</b>') : (L === 'uz' ? '📈 <b>Viloyatlar: 7 kun soatma-soat</b>' : '📈 <b>Области: 7 дней по часам</b>') });
    } }
  if (cmd === 'v') return videoMenu(env, chat.id, lang, (u && NAMES[u.region] && u.region) || 'UZ', u);  // the old 12 h / 3 days videos were replaced by the 15-day ones
  const admin = await kv(env, 'admin');
  // the admin answers a user: Reply to the forwarded message
  if (admin && String(chat.id) === admin && msg.reply_to_message && !cmd) {
    const to = env.DB && await env.DB.prepare('SELECT chat, lang FROM msgmap WHERE mid = ?1').bind(msg.reply_to_message.message_id).first();
    if (to) {
      const L = T[to.lang] ? to.lang : 'ru';
      await tg(env, 'sendMessage', { chat_id: to.chat, text: T[L].admAns });
      const r = await tg(env, 'copyMessage', { chat_id: to.chat, from_chat_id: chat.id, message_id: msg.message_id });
      const gone = !r.ok && /blocked|deactivated|chat not found|kicked/i.test(r.description || '');
      if (gone) for (const q of ['DELETE FROM subs WHERE chat_id = ?1', 'DELETE FROM notif WHERE chat_id = ?1', 'DELETE FROM mtn WHERE chat_id = ?1', 'UPDATE watch SET on_ = 0 WHERE chat_id = ?1']) await env.DB.prepare(q).bind(to.chat).run().catch(() => {});
      return tg(env, 'sendMessage', { chat_id: chat.id, text: r.ok ? '✅ Доставлено' : gone ? '🚫 Пользователь заблокировал бота или удалил аккаунт — ответ не доставлен. Рассылки ему отключены.' : `⚠️ Не доставлено: ${r.description || ''}`, reply_to_message_id: msg.message_id });
    }
  }
  if (cmd === 'cancel') { await saveUser(env, chat.id, { mode: '' }); return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].cancel }); }
  // the weather watch at the person's place: the answers to "where are you now?", then the question itself at each entry
  { const W = WX[lang] || WX.ru, wt = text.trim();
    if (wt === gx(lang).nbtn) return notifFc(env, chat.id, lang, true);  // "Notify me about forecasts"
    if (wt === gx(lang).non) return tg(env, 'sendMessage', { chat_id: chat.id, text: gx(lang).non, reply_markup: { inline_keyboard: [[{ text: gx(lang).noff, callback_data: `NY:${lang}:off` }]] } });
    if (wt === W.off) { await watchSet(env, chat.id, { on_: 0, asked: todayTZ() }); return tg(env, 'sendMessage', { chat_id: chat.id, text: W.offOk, reply_markup: replyKb(env, lang, (u && NAMES[u.region] && u.region) || 'UZ') }); }
    if (wt.startsWith(W.sameP)) { const w = await watchGet(env, chat.id); await watchSet(env, chat.id, { on_: 1, asked: todayTZ() });
      return tg(env, 'sendMessage', { chat_id: chat.id, text: W.onOk.replace('{p}', (w && w.name) || '📍'), parse_mode: 'HTML', reply_markup: replyKb(env, lang, (u && NAMES[u.region] && u.region) || 'UZ') }); }
    if (u && u.lang && !msg.location && !['now', 'loc'].includes(rkAct(wt)) && (cmd === 'start' || (u.seen && new Date(Date.parse(u.seen) + TZ * 3600e3).toISOString().slice(0, 10) < todayTZ()))) await watchAsk(env, chat.id, lang);
  }
  if (cmd === 'chan' && admin === String(chat.id)) {  // today's channel posts: which went out; "/chan resend sat" lets the next tick (every 20 min) send that one again
    const day = todayTZ(), K = { air: `chan_air_${day}`, p72: `chan_72t_${day}`, sat: `chan_sat_${day}`, hz: `chan_hz_${day}`, us: `chan_us_${day}`, p15: `chan_15t_${day}` };
    const nm = { air: '🌫 Качество воздуха', p72: '🎬 72 часа', sat: '🛰 Спутник', hz: '🧊 Гололёд / туман', us: '🎞 Республика на завтра', p15: '📅 15 дней (вс)' };
    const arg = text.trim().split(/\s+/).slice(1); if (arg[0] === 'resend' && K[arg[1]]) { await setKv(env, K[arg[1]], ''); return tg(env, 'sendMessage', { chat_id: chat.id, text: `🔁 ${nm[arg[1]]}: сниму отметку, следующий запуск (в :00, :20, :40) отправит пост, если сборка готова.` }); }
    const rows = []; for (const k of Object.keys(K)) rows.push(`${(await kv(env, K[k])) ? '✅' : '⬜️'} ${nm[k]}`);
    return tg(env, 'sendMessage', { chat_id: chat.id, text: `📣 <b>Посты канала за ${day}</b>\n${rows.join('\n')}\n\n✅ — отправлен, ⬜️ — не отправлен (ждёт сборки или времени)\n<code>/chan resend sat</code> — отправить ещё раз (air · p72 · sat · hz · us · p15)`, parse_mode: 'HTML' });
  }
  if (cmd === 'yt' && admin === String(chat.id)) {  // the YouTube / channel briefing, ready to publish
    const I = await (await fetch(`${base(env)}/prob/yt/index.json?t=${Date.now()}`)).json().catch(() => null);
    const want = (text.split(/\s+/)[1] || lang).toLowerCase(), b = I && (I.items.find(i => i.lang === want) || I.items[0]);
    if (!b) return tg(env, 'sendMessage', { chat_id: chat.id, text: '⏳ Видеообзора ещё нет.' });
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'upload_video' });
    const url = `${base(env)}/prob/${b.video}?v=${fresh()}`;
    let r = await tg(env, 'sendVideo', { chat_id: chat.id, video: url, caption: b.title, supports_streaming: true });
    if (!r.ok) { const f = await fetch(url); if (f.ok) { const fd = new FormData(); fd.append('chat_id', String(chat.id)); fd.append('caption', sig(b.title)); fd.append('supports_streaming', 'true'); fd.append('video', new Blob([await f.arrayBuffer()], { type: 'video/mp4' }), `osmon_${b.lang}.mp4`); r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendVideo`, { method: 'POST', body: fd })).json(); } }
    await tg(env, 'sendPhoto', { chat_id: chat.id, photo: `${base(env)}/prob/${b.thumb}?v=${fresh()}`, caption: 'YouTube thumbnail' });
    const t = await (await fetch(`${base(env)}/prob/${b.text}`)).text().catch(() => '');
    return tg(env, 'sendMessage', { chat_id: chat.id, text: (r.ok ? '' : `⚠️ ${r.description || ''}\n${url}\n\n`) + t.slice(0, 4000), disable_web_page_preview: true });
  }
  if (cmd === 'schedule' && admin === String(chat.id)) {  // everything the channel gets: fixed posts and the sections saved in the database
    const rows = (await env.DB.prepare('SELECT sec, hour FROM notif WHERE chat_id = ?1 ORDER BY hour, sec').bind(CHAN).all()).results || [];
    const fixed = ['≈07:00 — видео 72 часа (1 пост, uz·ru·en) + ответ по областям', '11:00 — карточка качества воздуха (1 пост, uz·ru·en)', 'вс — 15 дней (1 пост: видео + текст uz·ru·en + ответ по областям)', 'после 12:00 — метеограмма (если сборка дня готова)', 'с 10:00 — рубрики «история/климат» (1-го числа — итог месяца)'];
    return tg(env, 'sendMessage', { chat_id: chat.id, text: `📣 <b>Расписание канала</b> (время Ташкента)\n\n${fixed.map(x => '• ' + esc(x)).join('\n')}\n\n<b>Разделы из базы (час — раздел):</b>\n${rows.map(r => `${String(r.hour).padStart(2, '0')}:00 — ${esc(r.sec)}`).join('\n') || '—'}`, parse_mode: 'HTML' });
  }
  if (cmd === 'changes' && admin === String(chat.id)) return sendChanges(env, chat.id);
  if (cmd === 'dyn' && admin === String(chat.id)) return sendDynamics(env, chat.id);
  if (cmd === 'searches' && admin === String(chat.id)) {
    const S = await searchStats(env, 7);
    return tg(env, 'sendMessage', { chat_id: chat.id, parse_mode: 'HTML', text: `🔎 <b>Поиск городов за 7 дней</b>: ${S.tot}\n\n${S.top.map((x, i) => `${i + 1}. ${esc(x.q)} — ${x.n}`).join('\n') || '—'}${S.miss.length ? `\n\n❓ <b>Не нашлось</b>:\n${S.miss.map(x => `• ${esc(x.q)} — ${x.n}`).join('\n')}` : ''}` });
  }
  if ((cmd === 'users' || text === ADMIN_BTN) && admin === String(chat.id)) {
    // everyone who used the bot in the last 6 months: the count, the latest 50 in the message, the whole list as a table (CSV, opens in Excel)
    const since = new Date(Date.now() - 183 * 864e5).toISOString();
    const rows = (await env.DB.prepare('SELECT * FROM users WHERE seen > ?1 ORDER BY seen DESC').bind(since).all()).results;
    const n = (await env.DB.prepare('SELECT COUNT(*) AS n FROM users').first()).n;
    const lines = rows.slice(0, 50).map((x, i) => `${i + 1}. ${esc(x.name || '—')}${x.username ? ' @' + esc(x.username) : ''} · ${x.lang || '?'}${x.region ? ' · ' + (FLAG[x.region] || x.region) : ''} · ${tkt(x.seen)}`);
    const out = [`👤 <b>За 6 месяцев: ${rows.length}</b> (всего в боте: ${n}) · время Ташкента`, '', ...lines, ...(rows.length > 50 ? ['', `… и ещё ${rows.length - 50} — весь список в файле ниже 👇`] : [])]; let buf = '';
    for (const l of out) { if ((buf + l).length > 3800) { await tg(env, 'sendMessage', { chat_id: chat.id, text: buf, parse_mode: 'HTML' }); buf = ''; } buf += l + '\n'; }
    await tg(env, 'sendMessage', { chat_id: chat.id, text: buf, parse_mode: 'HTML' });
    const q = v => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`;
    const csv = '\ufeff' + [['№', 'Имя', 'Username', 'ID', 'Язык', 'Страна', 'Место', 'Первый раз', 'Последний раз'].map(q).join(';'),
      ...rows.map((x, i) => [i + 1, x.name, x.username ? '@' + x.username : '', x.chat_id, x.lang, x.region ? (NAMES[x.region] ? NAMES[x.region].ru : x.region) : '', x.place || '', x.first ? tkt(x.first) : '', tkt(x.seen)].map(q).join(';'))].join('\r\n');
    const fd = new FormData(); fd.append('chat_id', String(chat.id)); fd.append('caption', `👤 Пользователи за 6 месяцев: ${rows.length}`);
    fd.append('document', new Blob([csv], { type: 'text/csv' }), `osmon_users_6m_${new Date().toISOString().slice(0, 10)}.csv`);
    return fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd }).then(r => r.json());
  }
  if (cmd === 'admin') {
    if (!admin && env.DB) {  // the first one to send /admin becomes the bot's admin
      await setKv(env, 'admin', String(chat.id)); await adminMenu(env, chat.id);
      return tg(env, 'sendMessage', { chat_id: chat.id, text: '👑 Siz bot adminisiz / Вы — администратор бота.\n\nFoydalanuvchilar xabarlari shu yerga keladi. Javob berish uchun xabarga Reply qiling.\nСообщения пользователей будут приходить сюда. Чтобы ответить, нажмите «Ответить» (Reply) на сообщении.' });
    }
    if (admin === String(chat.id)) {
      const g = await env.DB.prepare("SELECT COUNT(*) AS n FROM subs WHERE type <> 'private'").first(), us = await env.DB.prepare('SELECT COUNT(*) AS n FROM users').first();
      const list = (await env.DB.prepare('SELECT title, type, region, lang, post_hour FROM subs ORDER BY added DESC LIMIT 30').all()).results;
      await adminMenu(env, chat.id);
      return tg(env, 'sendMessage', { chat_id: chat.id, reply_markup: ADMIN_KB, text: `👑 Admin  (/users — list, /yt ru|uz — YouTube briefing)\n👤 Users: ${us.n}\n👥 Groups: ${g.n}\n🔔 Daily (private): ${(await env.DB.prepare("SELECT COUNT(*) AS n FROM subs WHERE type = 'private'").first()).n}\n\n${list.map(x => `• ${x.type === 'private' ? '👤' : '👥'} ${x.title || '?'} — ${x.region} · ${x.lang} · ${hh(x.post_hour ?? POST_HOUR)}`).join('\n')}`.slice(0, 4000) });
    }
    await saveUser(env, chat.id, { lang, mode: 'contact' });
    return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].admAsk });
  }
  let placeOnly = false;  // "Farg‘ona" typed after "write to the admin" by mistake: a town name alone is a weather question
  if (u && u.mode === 'contact' && !cmd && text && text.trim().split(/\s+/).length <= 3 && !/[?!.,]/.test(text)) {
    const q = norm(text); placeOnly = (await searchPlaces(env, text)).some(p => [p[0], p[1], p[2], p[3]].some(x => norm(x) === q));
    if (placeOnly) await saveUser(env, chat.id, { mode: '' });
  }
  if (u && u.mode === 'contact' && !cmd && !placeOnly) {  // pass the message on to the admin
    await saveUser(env, chat.id, { mode: '' });
    if (!admin) return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].admOff });
    const f = msg.from || {}, who = `✉️ <b>${esc([f.first_name, f.last_name].filter(Boolean).join(' ') || '?')}</b>${f.username ? ' @' + esc(f.username) : ''} · <code>${chat.id}</code> · ${lang}`;
    const ids = [];
    if (text) { const r = await tg(env, 'sendMessage', { chat_id: admin, text: `${who}\n\n${esc(text)}`.slice(0, 4000), parse_mode: 'HTML' }); if (r.ok) ids.push(r.result.message_id); }
    else {
      const h = await tg(env, 'sendMessage', { chat_id: admin, text: who, parse_mode: 'HTML' }); if (h.ok) ids.push(h.result.message_id);
      const r = await tg(env, 'copyMessage', { chat_id: admin, from_chat_id: chat.id, message_id: msg.message_id }); if (r.ok) ids.push(r.result.message_id);
    }
    for (const id of ids) await env.DB.prepare('INSERT OR REPLACE INTO msgmap (mid, chat, lang) VALUES (?1, ?2, ?3)').bind(id, chat.id, lang).run();
    return tg(env, 'sendMessage', { chat_id: chat.id, text: ids.length ? T[lang].admSent : T[lang].admOff, reply_markup: replyKb(env, lang, (u && NAMES[u.region] && u.region) || 'UZ') });
  }
  if (cmd === 'region' || cmd === 'hudud') return cityPicker(env, chat.id, lang, (u && NAMES[u.region] && u.region) || 'UZ', u);  // the ☰ «choose the region»: the same picker as «📍 My city» (the confirmed place changes only after the choice is confirmed)
  if (cmd === 'guide') return sendGuide(env, chat.id, lang);
  if (cmd === 'alerts') { const A = await alertsData(env), rid = (u && NAMES[u.region] && u.region) || null; const it = A ? A.items.filter(i => !rid || i.region === rid) : []; return tg(env, 'sendMessage', { chat_id: chat.id, text: it.length ? alertText(it, lang) : AL[lang].none, parse_mode: 'HTML', ...(chat.id > 0 ? { reply_markup: { inline_keyboard: [[{ text: WQB[lang] || WQB.ru, callback_data: `WQ:${lang}` }]] } } : {}) }); }
  if (cmd === 'help') return tg(env, 'sendMessage', { chat_id: chat.id, text: HELP[lang], parse_mode: 'HTML', reply_markup: helpKb(lang) });
  if (cmd === 'bugun' || cmd === 'today') return sendHourly(env, chat.id, u && u.lang && T[u.lang] ? u.lang : cmd === 'today' ? 'ru' : 'uz', (u && NAMES[u.region] && u.region) || 'UZ');
  if (cmd === 'prognoz') return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].pick, reply_markup: countryRk(lang, u && u.region) });
  if (msg.text && !cmd) { const rr = parseRoute(msg.text); if (rr) return routeEntry(env, chat.id, lang, rr, admin); }  // "из Самарканда в Ташкент завтра в 8"
  if (msg.location) {  // weather right here
    const { latitude: la, longitude: lo } = msg.location;
    await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'typing' });
    const np = await nearestPlace(env, la, lo), r = await pointForecast(env, chat.id, lang, la, lo, np);
    // from now on: a message when it starts to rain or snow here, a storm, great heat or frost, strong wind — not in normal weather
    await watchSet(env, chat.id, { lat: la, lon: lo, name: np ? pname(np, lang) : `${la.toFixed(2)}, ${lo.toFixed(2)}`, lang, on_: 1, asked: todayTZ() });
    await tg(env, 'sendMessage', { chat_id: chat.id, text: (WX[lang] || WX.ru).onOk.replace('{p}', esc(np ? pname(np, lang) : (WX[lang] || WX.ru).here)), parse_mode: 'HTML', reply_markup: replyKb(env, lang, (u && NAMES[u.region] && u.region) || 'UZ') });
    return r;
  }
  if (!text) return;
  // the ☰ menu (and the buttons of the old keyboard that some chats still show): one action each, no duplicates
  {
    const rid = (u && NAMES[u.region] && u.region) || 'UZ', old = k => !cmd && Object.values(MK).some(m => m[k] === text);
    const rk = !cmd && rkAct(text);
    const act = rk === 'back' ? 'home' : rk === 'loc' ? 'location' : rk || (old('today') ? 'hourly' : old('d15') ? 'days' : old('video') ? 'video' : old('more') ? 'countries' : Object.values(PT).some(m => m.locBtn === text) ? 'location' : cmd);
    const ct = !cmd && !rk && contOf(text, lang);
    if (ct && CONT_REG[ct] && CONT_REG[ct].length && !['AS'].includes(ct)) {  // Europe, the Americas, Africa, Oceania: the whole continent's maps (rain, frost, ...) at once, not a list of countries
      const rid = CONT_REG[ct][0]; await saveUser(env, chat.id, { lang, region: rid });
      return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[rid] || '🌍'} <b>${NAMES[rid][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: replyKb(env, lang, rid) });
    }
    if (ct) return sendCountries(env, chat.id, lang, ct, 0);
    const cid = !cmd && !rk && countryOf(text);
    if (cid === 'world') {  // «The whole world»: the continents inside (and the world view itself as the first button)
      const C = CONT[lang] || CONT.ru, N = NAVX[lang] || NAVX.ru, k = t => [{ text: t, callback_data: `KT:${lang}:${t}` }];
      return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG.world} <b>${NAMES.world[lang]}</b> · ${{ ru: 'выберите часть света', uz: 'qit’ani tanlang', en: 'choose a continent' }[lang]}`, parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: `${FLAG.world} ${NAMES.world[lang]}`, callback_data: `CR:${lang}:world` }], k(C.AS), k(C.EU), k(C.AF), k(C.NA), k(C.SA), [{ text: N.back, callback_data: `L:${lang}` }]] } });
    }
    if (cid) {  // a country from the keyboard: remember it and show its menu
      await saveUser(env, chat.id, { lang, region: cid });
      return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[cid]} <b>${NAMES[cid][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: replyKb(env, lang, cid) });
    }
    if (!cmd && !rk && u && u.lang) {  // a city of the chosen country from the keyboard: the same 15-day layout as a searched town
      const C = (await cities(env, rid, lang)) || null, c = C && C.cities.find(x => x.name === text.trim());
      if (c && c.lat != null) return pointForecast(env, chat.id, lang, c.lat, c.lon, (await nearestPlace(env, c.lat, c.lon, 8)) || [c.name, c.name, c.en, c.name, rid, c.lat, c.lon, 0, 0], replyKb(env, lang, rid));
      if (c) {  // older city lists without coordinates: find the town by name in this country
        const q = norm(c.en || c.name), p = (await places(env)).find(p => p[4] === rid && [p[0], p[1], p[2], p[3]].some(x => norm(x) === q || norm(x) === norm(c.name)));
        if (p) return pointForecast(env, chat.id, lang, p[5], p[6], p, replyKb(env, lang, rid));
      }
    }
    const cbk = data => handle({ callback_query: { id: '0', from: msg.from, data, message: { chat, message_id: msg.message_id } } }, env);
    const rg = !cmd && !rk && parseRange(text);
    if (rg && rg[0] <= rg[1] && (Date.parse(rg[1]) - Date.parse(rg[0])) / 864e5 <= 15) return weekDays(env, chat.id, lang, rg[0], rg[1]);
    if (cmd === 'week' || cmd === 'hafta' || cmd === 'nedelya' || cmd === 'dekada') return fdMenu(env, chat.id, lang);
    
    if (['rain', 'video', 'hourly', 'evv', 'traj'].includes(act)) return videoMenu(env, chat.id, lang, rid, u);  // one menu for all the videos
    if (act === 'uzb') { if (rid !== 'UZ') await saveUser(env, chat.id, { lang, region: 'UZ' }); return subMenu(env, chat.id, lang, 'UZ', 'uzb', u); }
    if (act === 'world') return tg(env, 'sendMessage', { chat_id: chat.id, text: { ru: '🌍 <b>Мир</b> — выберите часть света или страну, или просто напишите название города (например: <b>Париж</b>, <b>Dubai</b>)', uz: '🌍 <b>Dunyo</b> — qit’a yoki davlatni tanlang yoki shahar nomini yozing (masalan: <b>Parij</b>, <b>Dubai</b>)', en: '🌍 <b>World</b> — pick a continent or a country, or just type a city name (e.g. <b>Paris</b>, <b>Dubai</b>)' }[lang], parse_mode: 'HTML', reply_markup: countryRk(lang, u && u.region) });
    if (act === 'fc' || act === 'mtnair' || act === 'settings' || act === 'more') return subMenu(env, chat.id, lang, rid, act === 'more' ? 'settings' : act, u);
    if (act === 'langpick') return tg(env, 'sendMessage', { chat_id: chat.id, text: '🌐 Tilni tanlang · Выберите язык · Choose the language', reply_markup: langKb('LS') });
    if (act === 'csearch') return tg(env, 'sendMessage', { chat_id: chat.id, text: { ru: '🔎 Напишите название или начало названия страны или города, например: <b>Каз</b>, <b>Уз</b>, <b>Таш</b>, <b>Герм</b>, <b>Дуб</b>.', uz: '🔎 Davlat yoki shahar nomini yoki boshini yozing, masalan: <b>Qoz</b>, <b>O‘zb</b>, <b>Tosh</b>, <b>Germ</b>, <b>Dub</b>.', en: '🔎 Type a country or city name or its beginning, e.g. <b>Kaz</b>, <b>Uzb</b>, <b>Tash</b>, <b>Germ</b>, <b>Dub</b>.' }[lang], parse_mode: 'HTML' });
    if (act === 'wkpick') return fdMenu(env, chat.id, lang);
    if (act === 'more') return moreMenu(env, chat.id, lang, rid);
    if (act === 'traj') return cbk(`V:${lang}:${rid}`);   // 21.12.2026: the moisture film is removed
    if (act === 'home') return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[rid]} <b>${NAMES[rid][lang]}</b> · ${T[lang].menu}`, parse_mode: 'HTML', reply_markup: replyKb(env, lang, rid) });
    if (act === 'days' || act === 'cities') return cityPicker(env, chat.id, lang, rid, u);
    if (act === 'help') return tg(env, 'sendMessage', { chat_id: chat.id, text: HELP[lang], parse_mode: 'HTML', reply_markup: helpKb(lang) });
    if (act === 'alerts') { if (rid === 'UZ') await sendRisk(env, chat.id, lang, false); await sendFog(env, chat.id, lang, rid, true); const A = await alertsData(env); const it = A ? A.items.filter(i => i.region === rid) : []; return tg(env, 'sendMessage', { chat_id: chat.id, text: it.length ? alertText(it, lang) : AL[lang].none, parse_mode: 'HTML', ...(chat.id > 0 ? { reply_markup: { inline_keyboard: [[{ text: WQB[lang] || WQB.ru, callback_data: `WQ:${lang}` }]] } } : {}) }); }
    if (act === 'video') {  // the video that matches the last forecast: that city's own video (Uzbekistan, Kazakhstan) or the country's
      const pl = u && u.place ? JSON.parse(u.place) : null, C = pl ? await cities(env, rid, lang) : null;
      const np = pl ? await nearestPlace(env, pl[0], pl[1], 8) : null;
      const ci = C ? C.cities.findIndex(c => c.video && (c.lat != null ? Math.hypot(c.lat - pl[0], (c.lon - pl[1]) * Math.cos(pl[0] * Math.PI / 180)) < 0.12 : np && (c.en === np[2] || norm(c.name) === norm(pname(np, lang))))) : -1;
      return cbk(ci >= 0 ? `Z:${lang}:${rid}:${ci}` : `V:${lang}:${rid}`);
    }
    if (act === 'reset') return cbk(`RS:${lang}`);
    if (act === 'hourly') return sendHourly(env, chat.id, lang, rid);
    if (act === 'outlook') return tg(env, 'sendMessage', { chat_id: chat.id, text: (WKX[lang] || WKX.ru).pick, reply_markup: weeksKb(lang) });
    if (act === 'dyn') return sendDyn(env, chat.id, lang);
    if (act === 'brief') { await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'typing' }); return sendBrief(env, chat.id, lang, rid); }
    if (act === 'mtn') return sendMountains(env, chat.id, lang);
    if (act === 'regions') return sendRegions(env, chat.id, lang, ADM.has(rid) ? rid : 'UZ');
    if (act === 'air') { await tg(env, 'sendChatAction', { chat_id: chat.id, action: 'typing' }); return sendAir(env, chat.id, lang, rid); }
    if (act === 'notif') return notifList(env, chat.id, lang);
    if (act === 'accuracy') return sendAccuracy(env, chat.id, lang);
    if (act === 'now' || act === 'today' || act === 'tomorrow') {  // today's weather as one quote: the person's place when it is inside the chosen country, else that country's capital — never a place from another country
      let pl = u && u.place ? JSON.parse(u.place) : null;
      if (pl && !(await inCountry(env, rid, +pl[0], +pl[1]))) pl = null;
      if (!pl && rid === 'UZ') pl = [41.311, 69.279];  // Uzbekistan: Tashkent
      if (!pl) { const C = (await cities(env, rid, lang).catch(() => null)) || (await cities(env, rid, 'ru').catch(() => null)), c0 = C && C.cities && C.cities.find(c => c.lat != null); pl = c0 ? [c0.lat, c0.lon] : null; }
      if (pl) return todayQuote(env, chat.id, lang, +pl[0], +pl[1], (await nearestPlace(env, +pl[0], +pl[1], 25)) || (rid === 'UZ' && Math.abs(pl[0] - 41.311) < 0.01 ? ['Ташкент', 'Toshkent', 'Tashkent', '', 'UZ', 41.311, 69.279] : null), act === 'tomorrow' ? 1 : 0);
      return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].locAsk, reply_markup: locOnce(lang) });
    }
    if (act === 'maps') return mapsMenu(env, chat.id, lang, rid);
    if (act === 'radar') return radarMenu(env, chat.id, lang);
    if (act === 'days') return cbk(`D:${lang}:${rid}`);
    if (act === 'video') return cbk(`V:${lang}:${rid}`);
    if (act === 'cities') return cbk(`Y:${lang}:${rid}`);
    if (act === 'daily') return cbk(`B:${lang}:${rid}`);
    if (act === 'countries' || act === 'prognoz') return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].pick, reply_markup: countryRk(lang, u && u.region) });
    if (act === 'location') return tg(env, 'sendMessage', { chat_id: chat.id, text: T[lang].locAsk, reply_markup: locOnce(lang) });
    if (act === 'site') return tg(env, 'sendMessage', { chat_id: chat.id, text: `${FLAG[rid]} ${NAMES[rid][lang]}`, reply_markup: { inline_keyboard: [[{ text: T[lang].site, web_app: { url: site(env, `prob/${rid}/${lang}/prob`) } }], [{ text: T[lang].rep, web_app: { url: site(env, 'map') } }]] } });
  }
  if (!cmd && u && u.lang && env.AI && isQuestion(text)) {  // a question in words: the assistant (falls back to the town search)
    const r = await askWeather(env, chat.id, u.lang, u, text).catch(e => { console.log('ask', e && e.stack); return null; });
    if (r) return r;
  }
  if (!cmd && u && u.lang) {  // a town name (also "погода в Самарканде завтра"): search it anywhere in the world
    const q = text.split(/\s+/).filter(w => !FILLER.has(norm(w))).join(' ').trim() || text;
    let found = await searchPlaces(env, q);
    for (const v of [q.replace(/(ом|ем|ой|ей|ах|ях|е|у|ю|а|я|и|ы)$/iu, ''), q.replace(/(dagi|da|ga|ning|ni|dan|de|da|ta|te|'?(d|t)[ae])$/iu, '')])  // "в Самарканде", "Samarqandda", "Antalya'da"
      if (!found.length && v.length >= 3 && v !== q) found = await searchPlaces(env, v);
    // countries by the beginning of their name too («Каз» → Казахстан, «Уз» → Узбекистан), in any of the bot's languages
    const nq = norm(q), cHits = nq.length >= 2 ? WORLD.filter(r => [r[1], r[2], r[3], WUZ[r[0]], NAMES[r[0]] && NAMES[r[0]].uz, NAMES[r[0]] && NAMES[r[0]].ru].filter(Boolean).some(n => norm(n).startsWith(nq) || norm(n).split(' ').some(w => w.startsWith(nq) && nq.length >= 3))).slice(0, 6) : [];
    // regions (viloyat / область) by the beginning of the name too: «Самарк» → Samarkand region, «Ферг» → Fergana region
    let rHits = [];
    if (nq.length >= 3) {
      const As = await Promise.all([...ADM].map(r => adminData(env, r).then(A => [r, A]).catch(() => [r, null])));
      for (const [r, A] of As) if (A) for (const a of A.adm1) if (['uz', 'ru', 'en'].some(l => { const n = norm(admName(a, l).replace(/ обл\.$| viloyati$| region$| Region$/, '')); return n.startsWith(nq); })) rHits.push([r, a]);
      rHits = rHits.slice(0, 4);
    }
    const cExact = cHits.find(r => [r[1], r[2], r[3], NAMES[r[0]] && NAMES[r[0]].uz].filter(Boolean).some(n => norm(n) === nq));
    if (cExact && !found.some(p => [p[0], p[1], p[2], p[3]].some(x => norm(x) === nq))) return sendCountry(env, chat.id, lang, cExact[0]);
    if ((cHits.length || rHits.length) && !found.some(p => [p[0], p[1], p[2], p[3]].some(x => norm(x) === nq))) {
      const rows = cHits.map(r => [{ text: `${flagOf(r[0])} ${wname(r, lang)}`, callback_data: `CY:${lang}:${r[0]}`, style: 'primary' }])
        .concat(rHits.map(([r, a]) => [{ text: `${FLAG[r]} ${admName(a, lang)}`, callback_data: `RD:${lang}:${r}:${a.id}` }]))
        .concat(found.slice(0, 6).map(p => [{ text: `${FLAG[p[4]] || '📍'} ${pname(p, lang)}${NAMES[p[4]] ? ', ' + NAMES[p[4]][lang] : ' (' + p[4] + ')'}`, callback_data: `Q:${lang}:${(+p[5]).toFixed(3)}:${(+p[6]).toFixed(3)}` }]));
      return tg(env, 'sendMessage', { chat_id: chat.id, text: PT[lang].pick, reply_markup: { inline_keyboard: rows } });
    }
    ctxLog(env, logSearch(env, q, found.length));
    if (found.length === 1 || (found.length && norm([found[0][0], found[0][1], found[0][2], found[0][3]].find(x => norm(x) === norm(q)) || '') === norm(q) && !found.slice(1).some(p => [p[0], p[1], p[2], p[3]].some(x => norm(x) === norm(q)))))
      return pointForecast(env, chat.id, lang, found[0][5], found[0][6], found[0]);
    if (found.length) return tg(env, 'sendMessage', { chat_id: chat.id, text: PT[lang].pick, reply_markup: { inline_keyboard: found.map(p => [{ text: `${FLAG[p[4]] || '📍'} ${pname(p, lang)}${NAMES[p[4]] ? ', ' + NAMES[p[4]][lang] : ' (' + p[4] + ')'}`, callback_data: `Q:${lang}:${p[5]}:${p[6]}` }]) } });
    return tg(env, 'sendMessage', { chat_id: chat.id, text: PT[lang].nf + '\n\n' + T[lang].menuHint });
  }
  return langPrompt(env, chat.id);
}
async function langPrompt(env, chatId) {
  const kb = langKb('S'), chat = { id: chatId };
  // until a language is chosen there is no bottom panel: a keyboard left from an earlier visit is taken away (a keyboard can only be removed by a message of its own: sent and deleted at once)
  if (chatId > 0) { const rm = await tg(env, 'sendMessage', { chat_id: chatId, text: '🌐', reply_markup: { remove_keyboard: true } }).catch(() => null); if (rm && rm.result) await tg(env, 'deleteMessage', { chat_id: chatId, message_id: rm.result.message_id }).catch(() => {}); }
  return tg(env, 'sendMessage', { chat_id: chat.id, parse_mode: 'HTML', reply_markup: kb, text: [
    '🇺🇿 ☀️ <b>Osmon</b> — ob-havo prognozi (ECMWF: IFS va AIFS)\n15 kunlik prognoz — uzoq muddatli, umumiy tendensiya. Aniq prognoz: 48 soatga (3 soatlik qadam) va 7 kunga — aynan sizning joyingiz uchun.\nTilni tanlang 👇',
    '🇷🇺 ☀️ <b>Osmon</b> — прогноз погоды (ECMWF: IFS и AIFS)\nПрогноз на 15 дней — долгосрочный, показывает общую тенденцию. Точечный прогноз: на 48 часов (шаг 3 часа) и на 7 дней — для вашего места.\nВыберите язык 👇',
    '🇬🇧 ☀️ <b>Osmon</b> — weather forecast (ECMWF: IFS and AIFS)\nThe 15-day forecast is long-range: it shows the general trend. The precise forecast is for 48 hours (3-hour steps) and 7 days, for your exact place.\nChoose your language 👇'].join('\n\n') });

}
// ---- 🤖 the assistant: a question in words → what, where and when (Workers AI) → the numbers (Open-Meteo: forecast, ERA5 history, last year) → a short answer
// the model only reads the question and writes the answer from the numbers given to it; the numbers come from the data, never from the model
const isQuestion = t => /\?|^(будет|будут|когда|сколько|какая|какой|какие|где|почему|нужен|нужно|можно|стоит|ли|а |как |что |qachon|qancha|qanday|qayerda|bormi|kerakmi|bo‘ladimi|boladimi|yog[‘']?adimi)/i.test(t.trim()) || t.trim().split(/\s+/).length >= 5;
const AIM = '@cf/meta/llama-3.3-70b-instruct-fp8-fast';
const ASKX = { ru: { think: '🤖 Смотрю данные…', nf: 'Не понял, о каком месте или времени вопрос. Напишите, например: «будет ли дождь в Самарканде в субботу?» или «сколько осадков было в мае против прошлого года в Ташкенте?»', src: '🤖 Ответ по данным ECMWF / ERA5 (Open-Meteo). Модель, не метеостанции.' },
  uz: { think: '🤖 Ma’lumotlarni ko‘ryapman…', nf: 'Qaysi joy yoki vaqt haqida so‘rayotganingizni tushunmadim. Masalan: «shanba kuni Samarqandda yomg‘ir bo‘ladimi?» yoki «Toshkentda may oyida o‘tgan yilga nisbatan qancha yog‘in bo‘ldi?»', src: '🤖 ECMWF / ERA5 ma’lumotlari asosida (Open-Meteo). Model, meteostansiya emas.' },
  en: { think: '🤖 Looking at the data…', nf: 'I did not understand which place or time you mean. Write, for example: “will it rain in Samarkand on Saturday?” or “how much rain fell in May against last year in Tashkent?”', src: '🤖 Answer from ECMWF / ERA5 data (Open-Meteo). A model, not weather stations.' } };
async function ai(env, messages, json) {
  const r = await env.AI.run(AIM, { messages, max_tokens: json ? 300 : 600, temperature: 0.2, ...(json ? { response_format: { type: 'json_object' } } : {}) });
  const t = r && (typeof r.response === 'string' ? r.response : JSON.stringify(r.response || ''));
  return t || '';
}
async function askWeather(env, chat, lang, u, text) {
  const L = lang === 'uz' ? 'uz' : 'ru', X = ASKX[lang] || ASKX[L], today = todayTZ(), wd = new Date(today + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'long', timeZone: 'UTC' });
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'typing' });
  // 1. what is asked
  const q = await ai(env, [{ role: 'system', content: `Today is ${today} (${wd}), Uzbekistan. Extract from the user's weather question a JSON object: {"weather": true|false (is it about weather/climate at all), "place": place name as written or null, "from": "YYYY-MM-DD", "to": "YYYY-MM-DD" (the dates asked about; "tomorrow", "Saturday", "this week", "in May" → concrete dates; if no date: today), "compare_last_year": true|false, "metric": "temp"|"rain"|"snow"|"wind"|"all"}. Only JSON.` }, { role: 'user', content: text }], true);
  let Q; try { Q = JSON.parse(q.slice(q.indexOf('{'), q.lastIndexOf('}') + 1)); } catch (e) { return null; }
  if (!Q || Q.weather === false) return null;
  // 2. where
  let lat, lon, name;
  if (Q.place) {
    let f = await searchPlaces(env, Q.place);
    if (!f.length) f = await searchPlaces(env, String(Q.place).replace(/(ом|ем|ой|ей|ах|ях|е|у|ю|а|я|и|ы|da|dagi|ga)$/iu, ''));
    if (f.length) { lat = f[0][5]; lon = f[0][6]; name = pname(f[0], lang); }
    else for (const v of [Q.place, String(Q.place).replace(/(ом|ем|ой|ей|ах|ях|е|у|ю|а|я|и|ы|da|dagi|ga)$/iu, '')]) {  // anywhere in the world: the Open-Meteo geocoder
      const g = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(v)}&count=1&language=${L}`).then(r => r.ok ? r.json() : null).catch(() => null);
      if (g && g.results && g.results[0]) { lat = g.results[0].latitude; lon = g.results[0].longitude; name = g.results[0].name; break; }
    }
  }
  if (lat == null) { const pl = u && u.place ? JSON.parse(u.place) : null; if (pl) { lat = +pl[0]; lon = +pl[1]; const np = await nearestPlace(env, lat, lon, 40); name = np ? pname(np, lang) : `${lat.toFixed(2)}, ${lon.toFixed(2)}`; } }
  if (lat == null) { if (Q.place) return tg(env, 'sendMessage', { chat_id: chat, text: X.nf }); [lat, lon] = BRC[u && u.region] || BRC.UZ; name = L === 'uz' ? 'Toshkent' : 'Ташкент'; }
  // 3. the numbers
  const ok = d => /^\d{4}-\d{2}-\d{2}$/.test(d || '');
  let a = ok(Q.from) ? Q.from : today, b = ok(Q.to) ? Q.to : a; if (b < a) [a, b] = [b, a];
  const day = 864e5, tD = Date.parse(today), maxF = new Date(tD + 15 * day).toISOString().slice(0, 10);
  if (b > maxF) b = maxF; if (a > b) a = b;
  if ((Date.parse(b) - Date.parse(a)) / day > 92) a = new Date(Date.parse(b) - 92 * day).toISOString().slice(0, 10);
  const V = 'temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,snowfall_sum,precipitation_probability_max,wind_gusts_10m_max';
  const loc = `latitude=${(+lat).toFixed(3)}&longitude=${(+lon).toFixed(3)}&timezone=auto&wind_speed_unit=ms`;
  const get = async (from, to) => {
    const fc = Date.parse(from) >= tD - 85 * day;  // recent and future: the forecast API (with its past days); older: the ERA5 archive
    const url = fc ? `https://api.open-meteo.com/v1/forecast?${loc}&daily=${V}&start_date=${from}&end_date=${to}&models=ecmwf_ifs025`
      : `https://archive-api.open-meteo.com/v1/archive?${loc}&daily=${V.replace(',precipitation_probability_max', '')}&start_date=${from}&end_date=${to}`;
    const j = await fetch(url).then(r => r.ok ? r.json() : null).catch(() => null); return j && j.daily ? j.daily : null;
  };
  const cur = await get(a, b); if (!cur) return null;
  const sh = d => new Date(Date.parse(d) - 364 * day).toISOString().slice(0, 10);
  const prev = Q.compare_last_year ? await get(sh(a), sh(b)) : null;
  const rows = cur.time.map((d, i) => [d, ...['temperature_2m_max', 'temperature_2m_min', 'temperature_2m_mean', 'precipitation_sum', 'snowfall_sum', 'precipitation_probability_max', 'wind_gusts_10m_max'].map(k => cur[k] ? cur[k][i] : null)]);
  const sum = (D, k) => D && D[k] ? +D[k].reduce((s, x) => s + (x || 0), 0).toFixed(1) : null, mean = (D, k) => D && D[k] ? +(D[k].filter(x => x != null).reduce((s, x) => s + x, 0) / Math.max(1, D[k].filter(x => x != null).length)).toFixed(1) : null;
  const facts = { place: name, today, period: [a, b], forecast_from: today, days: rows.length <= 31 ? rows.map(r => ({ date: r[0], tmax: r[1], tmin: r[2], tmean: r[3], rain_mm: r[4], snow_cm: r[5], rain_prob: r[6], gust_ms: r[7] })) : undefined,
    totals: { tmean: mean(cur, 'temperature_2m_mean'), rain_mm: sum(cur, 'precipitation_sum'), snow_cm: sum(cur, 'snowfall_sum'), rainy_days: cur.precipitation_sum.filter(x => x >= 1).length },
    ...(prev ? { last_year_same_weekdays: { period: [sh(a), sh(b)], tmean: mean(prev, 'temperature_2m_mean'), rain_mm: sum(prev, 'precipitation_sum'), snow_cm: sum(prev, 'snowfall_sum'), rainy_days: prev.precipitation_sum.filter(x => x >= 1).length } } : {}) };
  // 4. the answer, only from these numbers
  const ans = await ai(env, [{ role: 'system', content: `You are the weather assistant of the Telegram bot Osmon. Answer in ${L === 'uz' ? 'Uzbek (Latin script)' : 'Russian'}, briefly (2–6 short lines), friendly, with a few weather emoji. Use ONLY the numbers in DATA, never invent any; dates on or after "forecast_from" are a forecast, earlier ones are past data — say so when it matters. Round temperatures to whole degrees, rain to whole mm (or one decimal under 1 mm). If DATA cannot answer the question, say what you can tell from it. No markdown headers, no tables.` },
    { role: 'user', content: `Question: ${text}\nDATA: ${JSON.stringify(facts)}` }], false);
  if (!ans) return null;
  return tg(env, 'sendMessage', { chat_id: chat, text: `${esc(ans.trim()).slice(0, 3800)}\n\n<i>${X.src}</i>`, parse_mode: 'HTML', reply_markup: { inline_keyboard: [[{ text: L === 'uz' ? '📊 Dinamika' : '📊 Динамика', callback_data: `MA:${lang}:dyn` }, { text: L === 'uz' ? '⏱ Soatma-soat' : '⏱ По часам', callback_data: `MA:${lang}:hourly` }]] } })
    .then(r => r.ok ? r : tg(env, 'sendMessage', { chat_id: chat, text: `${ans.trim()}\n\n${X.src}`.slice(0, 4000) }));
}
// what people search for (admin statistics): daily totals per query, nothing about the person
function ctxLog(env, p) { if (env._ctx) env._ctx.waitUntil(p.catch(() => {})); else p.catch(() => {}); }
async function logSearch(env, q, n) {
  if (!env.DB) return; await db(env);
  await env.DB.prepare('INSERT INTO searches (day, q, found, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, q) DO UPDATE SET n = n + 1, found = ?3').bind(todayTZ(), norm(q).slice(0, 60), n ? 1 : 0).run();
}
async function searchStats(env, days = 7) {
  await db(env); const since = new Date(Date.now() + TZ * 3600e3 - days * 864e5).toISOString().slice(0, 10);
  const top = (await env.DB.prepare('SELECT q, SUM(n) AS n FROM searches WHERE day >= ?1 AND found = 1 GROUP BY q ORDER BY n DESC LIMIT 15').bind(since).all()).results;
  const miss = (await env.DB.prepare('SELECT q, SUM(n) AS n FROM searches WHERE day >= ?1 AND found = 0 GROUP BY q ORDER BY n DESC LIMIT 10').bind(since).all()).results;
  const tot = await env.DB.prepare('SELECT COALESCE(SUM(n),0) AS n FROM searches WHERE day >= ?1').bind(since).first();
  return { top, miss, tot: tot.n };
}
// forecast accuracy (prob/verify.py): the last 30 days, forecast for tomorrow against what happened
async function sendAccuracy(env, chat, lang) {
  const V = await memo('verify', 1800e3, async () => { const r = await fetch(`${base(env)}/prob/verify/index.json`, { cf: { cacheTtl: 1800 } }); return r.ok ? r.json() : null; });
  const X = { uz: { t: '🎯 <b>Prognoz aniqligi</b> (oxirgi 30 kun)', rain: 'Yog‘in bor/yo‘q to‘g‘ri topildi', temp: 'Harorat xatosi o‘rtacha', t2: '±2° ichida', city: 'Shaharlar bo‘yicha', wait: 'Tekshiruv boshlandi: ertangi prognozlar saqlanmoqda, birinchi natijalar 2–3 kunda chiqadi.', how: 'Ertangi kun prognozi (24–48 soat oldin) haqiqiy ob-havo bilan solishtiriladi: yog‘in ≥ 1 mm, ehtimol ≥ 50 % = «yog‘in».', days: 'kun' },
    ru: { t: '🎯 <b>Точность прогноза</b> (последние 30 дней)', rain: 'Угадано «будут осадки / нет»', temp: 'Средняя ошибка температуры', t2: 'в пределах ±2°', city: 'По городам', wait: 'Проверка запущена: прогнозы на завтра сохраняются, первые результаты — через 2–3 дня.', how: 'Прогноз на завтра (за 24–48 ч) сравнивается с фактической погодой: осадки ≥ 1 мм, вероятность ≥ 50 % = «будут осадки».', days: 'дн.' },
    en: { t: '🎯 <b>Forecast accuracy</b> (last 30 days)', rain: 'Rain / no rain right', temp: 'Mean temperature error', t2: 'within ±2°', city: 'Cities', wait: 'Checking has started: tomorrow’s forecasts are being saved, the first results in 2–3 days.', how: 'The forecast for tomorrow (made 24–48 h before) is compared with the real weather: precipitation ≥ 1 mm, chance ≥ 50% = «precipitation».', days: 'days' } }[lang] || null;
  const o = V && (V.uz || V.overall);
  if (!o) return tg(env, 'sendMessage', { chat_id: chat, text: `${X.t}

${X.wait}`, parse_mode: 'HTML' });
  const rows = (V.cities || []).filter(c => c.n).slice(0, 14).map(c => `${(c.name[lang] || c.name.ru).padEnd(12).slice(0, 12)} ${String(c.rain).padStart(3)}%  ±${c.t_mae ?? '—'}°`);
  const text = [X.t, '', `☂️ ${X.rain}: <b>${o.rain}%</b>`, ...(o.t_mae != null ? [`🌡 ${X.temp}: <b>±${o.t_mae}°</b> (${o.t2}% ${X.t2})`] : []), `📅 ${V.days.length} ${X.days} · ${o.n}`,
    ...(rows.length ? ['', `<b>${X.city}</b>`, qTbl(rows)] : []), `<i>${X.how}</i>`].join('\n');
  return tg(env, 'sendMessage', { chat_id: chat, text, parse_mode: 'HTML' });
}
// interactive menus: a menu message turns into the next menu in place (no new message); forecasts, videos and long texts stay
async function say(env, cb, payload) {
  const m = cb && cb.id !== '0' && cb.message;
  if (payload.reply_markup && payload.reply_markup.keyboard) {  // the answer brings the keyboard under the input: the dialog's own buttons go away
    if (m) await tg(env, 'editMessageReplyMarkup', { chat_id: payload.chat_id, message_id: m.message_id, reply_markup: { inline_keyboard: [] } });
    return tg(env, 'sendMessage', payload);
  }
  if (m && typeof m.text === 'string' && m.text.length < 260 && !/<pre>|<blockquote>|☂️|🧥/.test(m.text)) {
    const r = await tg(env, 'editMessageText', { ...payload, message_id: m.message_id });
    if (r.ok || /not modified/.test(r.description || '')) return r;
  }
  return tg(env, 'sendMessage', payload);
}
const KV_MEMO = new Map(), KV_HOT = new Set(['admin']);  // rarely changing keys kept in memory for a minute
async function kv(env, k) { if (!env.DB) return null; const m = KV_HOT.has(k) && KV_MEMO.get(k); if (m && Date.now() - m.t < 60e3) return m.v;
  await db(env); const r = await env.DB.prepare('SELECT v FROM meta WHERE k = ?1').bind(k).first(), v = r ? r.v : null; if (KV_HOT.has(k)) KV_MEMO.set(k, { t: Date.now(), v }); return v; }
async function setKv(env, k, v) { await db(env); KV_MEMO.delete(k); await env.DB.prepare('INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)').bind(k, v).run(); }
async function getUser(env, id) { if (!env.DB) return null; await db(env); const u = await env.DB.prepare('SELECT * FROM users WHERE chat_id = ?1').bind(id).first(); if (u && u.lang === 'tr') u.lang = 'en'; return u; }  // Turkish was replaced by English
const who = f => (f ? { name: [f.first_name, f.last_name].filter(Boolean).join(' ') || null, username: f.username || null } : {});
async function saveUser(env, id, f) {
  if (!env.DB) return; await db(env);
  await env.DB.prepare('INSERT INTO users (chat_id, lang, mode, name, seen, region, username, place, first) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?5) ON CONFLICT(chat_id) DO UPDATE SET lang = COALESCE(?2, lang), mode = COALESCE(?3, mode), name = COALESCE(?4, name), seen = ?5, region = COALESCE(?6, region), username = COALESCE(?7, username), place = COALESCE(?8, place)')
    .bind(id, f.lang ?? null, f.mode ?? null, f.name ?? null, new Date().toISOString(), f.region ?? null, f.username ?? null, f.place ?? null).run();
  if (id > 0) await env.DB.prepare('INSERT OR IGNORE INTO daily (day, chat_id) VALUES (?1, ?2)').bind(todayTZ(), id).run();  // people only, not groups
}
// the PDF guide: uploaded once from the repository, then re-sent by Telegram's file_id
const GUIDE_V = 3;
async function sendGuide(env, chat, lang) {
  const key = `guide${GUIDE_V}_${lang}`, fid = await kv(env, key);
  if (fid) { const r = await tg(env, 'sendDocument', { chat_id: chat, document: fid, caption: T[lang].guideCap }); if (r.ok) return r; }
  await tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_document' });
  const f = await fetch(`https://raw.githubusercontent.com/otabekvafoev92-del/ob-havo-ecmwf/main/telegram/guide/osmon_guide_${lang}.pdf`);
  if (!f.ok) return tg(env, 'sendMessage', { chat_id: chat, text: HELP[lang], parse_mode: 'HTML' });
  const fd = new FormData();
  fd.append('chat_id', String(chat)); fd.append('caption', sig(T[lang].guideCap));
  fd.append('document', new Blob([await f.arrayBuffer()], { type: 'application/pdf' }), `Osmon_${lang === 'ru' ? 'instrukciya' : lang === 'en' ? 'guide' : 'yoriqnoma'}.pdf`);
  const r = await (await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd })).json();
  if (r.ok && r.result.document && env.DB) await setKv(env, key, r.result.document.file_id);
  return r;
}


async function sendToday(env, chat, lang, id, group) {
  const M = await manifest(env);
  const days = M && M.items.find(i => i.region === id && i.lang === lang && i.product === 'days');
  const text = days && forecastText(days, lang, NAMES[id][lang], id, { more: group ? 3 : 0 });
  if (!text) return tg(env, 'sendMessage', { chat_id: chat, text: T[lang].none });
  return tg(env, 'sendMessage', { chat_id: chat, text, parse_mode: 'HTML', reply_markup: group ? postKb(env, lang, id) : menuKb(env, lang, id), disable_web_page_preview: true });
}

/* ---------- groups: subscriptions and automatic posts ---------- */
// the schema check (~37 statements, one D1 round trip each) runs ONCE per worker instance, not on every kv()/query: 10.12.2026 «ускорь бота в два раза»
let DB_READY = null;
function db(env) { return DB_READY || (DB_READY = dbInit(env).catch(e => { DB_READY = null; throw e; })); }
async function dbInit(env) {
  await env.DB.exec('CREATE TABLE IF NOT EXISTS subs (chat_id INTEGER PRIMARY KEY, title TEXT, type TEXT, region TEXT, lang TEXT, last_run TEXT, added TEXT)');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, lang TEXT, mode TEXT, name TEXT, seen TEXT)');
  try { await env.DB.exec('ALTER TABLE users ADD COLUMN region TEXT'); } catch (e) { /* already there */ }
  try { await env.DB.exec('ALTER TABLE users ADD COLUMN username TEXT'); } catch (e) { /* already there */ }
  for (const c of ['place TEXT', 'first TEXT', 'sub_ok INTEGER', 'sub_at TEXT', 'sub_chk TEXT', 'reg TEXT', 'lat REAL', 'lon REAL', 'city TEXT', 'country TEXT', 'tz TEXT', 'loc_ok INTEGER', 'notif_on INTEGER', 'p_lat REAL', 'p_lon REAL', 'p_city TEXT', 'p_country TEXT', 'p_tz TEXT']) { try { await env.DB.exec(`ALTER TABLE users ADD COLUMN ${c}`); } catch (e) { /* already there */ } }
  await env.DB.exec('CREATE TABLE IF NOT EXISTS msgmap (mid INTEGER PRIMARY KEY, chat INTEGER, lang TEXT)');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS searches (day TEXT, q TEXT, found INTEGER, n INTEGER, PRIMARY KEY (day, q))');
  try { await env.DB.exec('ALTER TABLE subs ADD COLUMN post_hour INTEGER'); } catch (e) { /* already there */ }
  try { await env.DB.exec('ALTER TABLE subs ADD COLUMN alert_run TEXT'); } catch (e) { /* already there */ }
  await env.DB.exec('CREATE TABLE IF NOT EXISTS mtn (chat_id INTEGER PRIMARY KEY, lang TEXT, ver TEXT, added TEXT)');
  // who used the bot on which day (Tashkent date) and a daily snapshot of the auto-send subscriptions: for the admin's 📈 Динамика
  await env.DB.exec('CREATE TABLE IF NOT EXISTS daily (day TEXT, chat_id INTEGER, PRIMARY KEY (day, chat_id))');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS dstat (day TEXT PRIMARY KEY, prv INTEGER, grp INTEGER, mtn INTEGER, users INTEGER)');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS uses (day TEXT, k TEXT, n INTEGER, PRIMARY KEY (day, k))');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS watch (chat_id INTEGER PRIMARY KEY, lat REAL, lon REAL, name TEXT, lang TEXT, on_ INTEGER, asked TEXT, st TEXT, checked TEXT)');
  await env.DB.exec('CREATE TABLE IF NOT EXISTS notif (chat_id INTEGER, sec TEXT, hour INTEGER, lang TEXT, region TEXT, last_day TEXT, added TEXT, PRIMARY KEY (chat_id, sec))');
}
async function sub(env, chat) { if (!env.DB) return null; await db(env); return env.DB.prepare('SELECT * FROM subs WHERE chat_id = ?1').bind(chat).first(); }
async function saveSub(env, chat, regions, lang, lastDay, hour = POST_HOUR) {
  if (!env.DB) return; await db(env);
  await env.DB.prepare('INSERT INTO subs (chat_id, title, type, region, lang, last_run, added, post_hour) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8) ON CONFLICT(chat_id) DO UPDATE SET title = ?2, region = ?4, lang = ?5, last_run = ?6, post_hour = ?8')
    .bind(chat.id, chat.title || chat.first_name || '', chat.type, regions.join(','), lang, lastDay || '', new Date().toISOString(), hour).run();
}
async function memberChange(m, env) {
  const chat = m.chat, st = m.new_chat_member && m.new_chat_member.status;
  if (chat.type === 'private') { if (st === 'kicked' && env.DB) { await db(env); await env.DB.prepare('DELETE FROM subs WHERE chat_id = ?1').bind(chat.id).run(); } return; }
  if (st === 'left' || st === 'kicked') { if (env.DB) { await db(env); for (const t of ['subs', 'notif', 'mtn']) await env.DB.prepare(`DELETE FROM ${t} WHERE chat_id = ?1`).bind(chat.id).run(); } return; }
  if ((st === 'member' || st === 'administrator') && !(await sub(env, chat.id))) {
    await saveSub(env, chat, ['UZ'], 'uz', '');  // default until an admin chooses
    return tg(env, 'sendMessage', { chat_id: chat.id, text: T.uz.gHi + '\n\n' + T.ru.gHi, reply_markup: langKb('GL') });
  }
}
async function isAdmin(env, chat, user, senderChat) {
  if (chat.type === 'channel') return true;
  if (senderChat && senderChat.id === chat.id) return true;  // an anonymous admin writes as the group itself
  if (!user) return false;
  if (user.id === 1087968824) return true;  // @GroupAnonymousBot = anonymous admin  // only admins can press buttons under a channel's own post anyway
  const r = await tg(env, 'getChatMember', { chat_id: chat.id, user_id: user.id });
  if (!r.ok) console.log('getChatMember', chat.id, user.id, r.description);
  return r.ok && ['creator', 'administrator'].includes(r.result.status);
}
// one forecast post: the precipitation video with today, tomorrow and the next days in the caption, and link buttons
async function post(env, M, chat, lang0, id0, bot) {
  const lang = T[lang0] ? lang0 : 'uz', id = NAMES[id0] ? id0 : 'UZ';
  const items = M.items.filter(i => i.region === id && i.lang === lang);
  const days = items.find(i => i.product === 'days');
  let vids = ['prob', 'temp', 'cloud', 'wind'].map(p => items.find(i => (i.product || 'prob') === p)).filter(Boolean);
  if (!vids.length) vids = ['prob', 'temp', 'cloud', 'wind'].map(p => M.items.find(i => i.region === id && i.lang === 'ru' && (i.product || 'prob') === p)).filter(Boolean);
  const updated = M.run.slice(8, 10) + '.' + M.run.slice(5, 7) + ' ' + M.run.slice(11, 16) + ' UTC';
  const cap = forecastText(days, lang, NAMES[id][lang], id, { more: 3, foot: T[lang].swipe, limit: 860 });
  if (!cap) return { ok: false, description: 'no data' };
  const nv = await newVids(id, lang);
  if (!vids.length && !nv.length) return tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', reply_markup: postKb(env, lang, id, bot, chat), disable_web_page_preview: true });
  const media = nv.length ? nv.map(u => ({ type: 'video', media: `${u}?v=${Math.floor(Date.now() / 1800e3)}`, supports_streaming: true })) : vids.map(v => ({ type: 'video', media: `${base(env)}/prob/${v.video}?v=${fresh()}`, supports_streaming: true }));
  media[0].caption = cap; media[0].parse_mode = 'HTML';
  let r = await tg(env, 'sendMediaGroup', { chat_id: chat, media });
  // Telegram could not take the videos by link (too big, the site slow): try the two lightest ones, then the text alone.
  // (Uploading the files from here broke the whole daily sending: "Network connection lost" on ~50 MB of video.)
  const gone = x => /kicked|blocked|deactivated|not a member|chat not found|have no rights|was deleted/i.test(x.description || '');
  if (!r.ok && !gone(r)) { console.log('album', chat, id, r.description); const m2 = media.slice(-2); m2[0] = { ...m2[0], caption: cap, parse_mode: 'HTML' }; r = await tg(env, 'sendMediaGroup', { chat_id: chat, media: m2 }); }
  if (!r.ok && !gone(r)) r = await tg(env, 'sendMessage', { chat_id: chat, text: cap, parse_mode: 'HTML', reply_markup: postKb(env, lang, id, bot, chat), disable_web_page_preview: true });
  if (!r.ok) return r;
  // weather by city for today, with the buttons the album cannot carry
  const lines = await cityLines(env, id, lang);
  if (lines) await tg(env, 'sendMessage', { chat_id: chat, text: `${T[lang].cTitle} · ${FLAG[id]} <b>${esc(NAMES[id][lang])}</b>\n\n${lines}`.slice(0, 4000), parse_mode: 'HTML', reply_markup: postKb(env, lang, id, bot, chat), disable_web_page_preview: true });
  return r;
}

// is the data on the site fresh? (site/build.json: when the last build finished). Normally a new build every ~3 hours;
// over 5 hours means an update was skipped or late (the watchdog in staleTick is already restarting it)
const FRESH_H = 5, HOLD_MAX_H = 3;  // wait for fresh data at most 3 hours past the person's hour, then send what there is
async function siteFresh(env) {
  const B = await fetch(`${base(env)}/build.json?t=${Date.now()}`).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!B || !B.built) return { fresh: true, age: 0 };  // no stamp yet: do not hold anything
  const age = (Date.now() - Date.parse(B.built)) / 3600e3;
  // a build made after midnight (Tashkent) is today's forecast: the morning sends (from 06:00) go out on time with it
  const sameDay = new Date(Date.parse(B.built) + TZ * 3600e3).toISOString().slice(0, 10) === new Date(Date.now() + TZ * 3600e3).toISOString().slice(0, 10);
  return { fresh: age < FRESH_H || sameDay, age, built: B.built };
}
// one invitation for the people who use the bot without the daily forecast: today's forecast for their country and a
// button to get it every morning. Each person gets it once at most (table invited), in small batches per call
const INV = { ru: { head: '☀️ Свежий прогноз от Osmon', btn: '🔔 Получать прогноз каждое утро', tip: 'Хотите получать такой прогноз каждый день в удобное время? Нажмите кнопку ниже.' },
              uz: { head: '☀️ Osmon’dan yangi prognoz', btn: '🔔 Har kuni ertalab prognoz olish', tip: 'Bunday prognozni har kuni qulay vaqtda olishni xohlaysizmi? Quyidagi tugmani bosing.' },
              en: { head: '☀️ Fresh forecast from Osmon', btn: '🔔 Get the forecast every morning', tip: 'Want this forecast every day at the time you like? Tap the button below.' } };
async function invite(env, n) {
  if (!env.DB) return { ok: false }; await db(env);
  await env.DB.exec('CREATE TABLE IF NOT EXISTS invited (chat_id INTEGER PRIMARY KEY, at TEXT, ok INTEGER)');
  const rows = (await env.DB.prepare('SELECT u.chat_id, u.lang, u.region FROM users u WHERE u.chat_id > 0 AND u.chat_id NOT IN (SELECT chat_id FROM subs) AND u.chat_id NOT IN (SELECT chat_id FROM invited) LIMIT ?1').bind(Math.min(20, n)).all()).results;
  if (!rows.length) return { ok: true, sent: 0, left: 0 };
  const M = await manifest(env, true); if (!M) return { ok: false, error: 'no manifest' };
  let sent = 0, failed = 0;
  for (const u of rows) {
    if (!(await canNotify(env, u.chat_id))) continue;
    const lang = INV[u.lang] ? u.lang : 'uz', id = NAMES[u.region] ? u.region : 'UZ', X = INV[lang];
    await env.DB.prepare('INSERT OR REPLACE INTO invited (chat_id, at, ok) VALUES (?1, ?2, 0)').bind(u.chat_id, new Date().toISOString()).run();  // first: never twice
    const days = M.items.find(i => i.region === id && i.lang === lang && i.product === 'days') || M.items.find(i => i.region === id && i.lang === 'ru' && i.product === 'days');
    const txt = forecastText(days, lang, NAMES[id][lang], id, { more: 3 });
    if (!txt) { failed++; continue; }
    const r = await tg(env, 'sendMessage', { chat_id: u.chat_id, text: `<b>${X.head}</b>\n\n${txt}\n\n${X.tip}`.slice(0, 4000), parse_mode: 'HTML', disable_web_page_preview: true,
      reply_markup: { inline_keyboard: [[{ text: X.btn, callback_data: `B:${lang}:${id}`, style: 'success' }]] } });
    if (r.ok) { sent++; await env.DB.prepare('UPDATE invited SET ok = 1 WHERE chat_id = ?1').bind(u.chat_id).run(); } else failed++;
  }
  const left = ((await env.DB.prepare('SELECT COUNT(*) AS n FROM users WHERE chat_id > 0 AND chat_id NOT IN (SELECT chat_id FROM subs) AND chat_id NOT IN (SELECT chat_id FROM invited)').first()) || {}).n || 0;
  return { ok: true, sent, failed, left };
}
async function broadcast(env) {
  if (!env.DB) return { ok: false, error: 'no DB' };
  await db(env);
  const hour = new Date(Date.now() + TZ * 3600e3).getUTCHours(), day = todayTZ();
  let due = (await env.DB.prepare("SELECT * FROM subs WHERE COALESCE(last_run, '') <> ?1 AND COALESCE(post_hour, ?3) <= ?2 ORDER BY COALESCE(post_hour, ?3) LIMIT ?4").bind(day, hour, POST_HOUR, PER_TICK * 3).all()).results;
  if (!due.length) return { ok: true, day, hour, due: 0 };
  // late data: the daily posts wait (not marked as sent) and go out at the first run after the fresh data arrives —
  // unless the wait is already 3 hours past the chosen hour; then the forecast we have is better than none
  const F = await siteFresh(env);
  if (!F.fresh) {
    const waiting = due.filter(s => hour - (s.post_hour ?? POST_HOUR) < HOLD_MAX_H);
    due = due.filter(s => hour - (s.post_hour ?? POST_HOUR) >= HOLD_MAX_H);
    if (waiting.length && (await kv(env, 'hold_day')) !== day) {
      await setKv(env, 'hold_day', day); const a = await kv(env, 'admin');
      if (a) await tg(env, 'sendMessage', { chat_id: a, text: `⏳ Утренняя рассылка ждёт свежих данных: на сайте данные ${Math.round(F.age)} ч назад. Как только сборка закончится, рассылка уйдёт сразу (самое позднее — через ${HOLD_MAX_H} ч после времени подписчика, с тем, что есть).` });
    }
    if (!due.length) return { ok: true, day, hour, due: 0, held: waiting.length };
  }
  due = due.slice(0, PER_TICK);
  const M = await manifest(env, true);
  if (!M) return { ok: false, error: 'no manifest' };
  const me = await tg(env, 'getMe', {}), bot = me.ok ? me.result.username : '';
  let sent = 0;
  for (const s of due) {
    // the daily post goes to everyone who is in the list of subscriptions (they did not turn it off: «Turn off» deletes the row); the personal «notify me» switch and the place/channel checks belong to the other notifications
    let gone = false;
    for (const r of (regionsOf(s).length ? regionsOf(s) : ['UZ'])) {
      const res = await post(env, M, s.chat_id, s.lang, r, s.type === 'private' ? '' : bot).catch(e => { console.log('post', s.chat_id, r, e && e.stack); return { ok: false, description: String(e) }; });  // one bad chat never stops the rest
      if (res.ok) sent++;
      // the bot was removed or cannot write there: forget the chat
      if (!res.ok && [400, 403].includes(res.error_code) && /kicked|blocked|deactivated|not a member|chat not found|have no rights|was deleted/i.test(res.description || '')) { gone = true; break; }
    }
    if (gone && s.chat_id > 0) await env.DB.prepare('DELETE FROM subs WHERE chat_id = ?1').bind(s.chat_id).run();   // groups stay in the list whatever the answer of Telegram (one failed send does not switch a group off)
    else await env.DB.prepare('UPDATE subs SET last_run = ?2 WHERE chat_id = ?1').bind(s.chat_id, day).run();
  }
  return { ok: true, day, run: M.run, due: due.length, sent };
}

/* ---------- visit counter for the website (by country and city) ----------
   The site sends one POST /hit per visitor per day; Cloudflare already knows the visitor's country and city
   (request.cf), so nothing is stored about the person: only daily totals per city. GET /stats returns the totals. */
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-methods': 'GET,POST,OPTIONS', 'access-control-allow-headers': 'content-type' };
async function visits(req, env, url) {
  if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
  const json = (o, extra = {}) => new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json; charset=utf-8', ...CORS, ...extra } });
  if (!env.DB) return json({ ok: false, error: 'no database (bind a D1 database as DB)' });
  await env.DB.exec('CREATE TABLE IF NOT EXISTS hits (day TEXT, country TEXT, city TEXT, n INTEGER, PRIMARY KEY (day, country, city))');
  if (url.pathname === '/hit' && req.method === 'POST') {
    const cf = req.cf || {}, day = new Date().toISOString().slice(0, 10);
    const country = String(cf.country || '??').slice(0, 2), city = String(cf.city || '').slice(0, 60);
    await env.DB.prepare('INSERT INTO hits (day, country, city, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, country, city) DO UPDATE SET n = n + 1').bind(day, country, city).run();
    return json({ ok: true });
  }
  const day = new Date().toISOString().slice(0, 10);
  const one = async (q, ...a) => (await env.DB.prepare(q).bind(...a).all()).results;
  const [tot] = await one('SELECT COALESCE(SUM(n),0) AS n FROM hits');
  const [today] = await one('SELECT COALESCE(SUM(n),0) AS n FROM hits WHERE day = ?1', day);
  const countries = await one('SELECT country, SUM(n) AS n FROM hits GROUP BY country ORDER BY n DESC LIMIT 12');
  const cities = await one("SELECT country, city, SUM(n) AS n FROM hits WHERE city <> '' GROUP BY country, city ORDER BY n DESC LIMIT 12");
  return json({ ok: true, total: tot.n, today: today.n, countries, cities }, { 'cache-control': 'public, max-age=300' });
}
