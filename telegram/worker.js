// Osmon ob-havo · the Telegram bot @ObHavo_ECMWF_bot (Cloudflare Worker) — the working control panel of 23.12.2026 (the owner's brief «панель управления»).
//
// /start:        a new user → the logo, a greeting by name, the language (asked once) → the channel check (@osmon_obhavo, «Проверить подписку», no «Позже»)
//                → the main menu; a known user → the main menu in his language after the check. Settings, favourites and notifications are never reset.
// Main menu:     🇺🇿 Uzbekistan | 📍 Districts / 🌍 World | ⛰️ Mountains / 🌍 Europe | 🌏 Asia / ⭐ My places | 🔔 Notifications / ⚙️ Settings | ℹ️ About
//                (+ 🛡️ Admin panel for the owner only). Every nested screen has «⬅️ Back | 🏠 Main menu»; menus are edited in place.
// Channel:       leaving @osmon_obhavo pauses the forecasts and the notifications (settings kept); joining again resumes them, with no backlog.
//                A temporary Telegram error is never taken for an unsubscription.
// Commands:      the user list in Russian / Uzbek (per the chosen language); the owner's own list adds the admin commands.
// Admin:         by Telegram user ID only (the worker's ADMIN_IDS + the owner stored in D1 meta «admin»), checked on every command and every tap;
//                mass sending, deleting posts and schedule changes need a second confirmation. All numbers come from D1 / Telegram / GitHub / ECMWF —
//                nothing is invented: what has no data says so.
// Webhook:       a secret token (Telegram's X-Telegram-Bot-Api-Secret-Token) is set once, so nobody can post fake updates (fake «owner» taps).

export const VERSION = '2026-12-23 · panel 1';
export const REPO = 'otabekvafoev92-del/ob-havo-ecmwf';
const RAW = `https://raw.githubusercontent.com/${REPO}`;
export const LANGS = ['uz', 'ru'];
export const TERR = ['uz', 'world', 'europe', 'asia', 'eurasia'];   // + Eurasia (the owner, 29.12.2026)
export const LAYERS = ['temp', 'precip', 'wind'];
export const PERIODS = ['72h', '7d', '14d'];
export const WLAYERS = ['temp', 'precip', 'cloud', 'wind'];   // + the 10 m wind film (29.12.2026)
export const ULAYERS = ['temp', 'precip', 'cloud', 'wind'];   // the Uzbekistan films
export const CHAN = -1005868797289;
export const CHAN_USER = 'osmon_obhavo';
export const BOT_USER = 'ObHavo_ECMWF_bot';
const TZ = 5;

export const FILES = {
  video: (terr, layer, per, L) => `${RAW}/video/${terr}/${layer}_${per}_${L}.mp4`,
  wfilm: (terr, layer) => `${RAW}/world-live/${terr}/${layer}_7d_uz.mp4`,   // the Uzbek film for everyone, the caption in the user's language (the owner, 25.12.2026)   // world / Europe / Asia, 7 days (tools/world, world.yml)
  wmeta: terr => `${RAW}/world-live/${terr}/video.json`,
  film: (layer, per) => `${RAW}/radar-live/uz/${layer}_${per}_uz.mp4`,   // Uzbekistan: temperature, precipitation, cloud — the films are in Uzbek for every user (the owner, 24.12.2026); the caption is in the user's language
  filmMeta: () => `${RAW}/radar-live/uz/video.json`,
  week: (terr, layer, monday, L) => `${RAW}/week/${terr}/${layer}_${monday}_${L}.png`,
  short: L => `${RAW}/short/short_${L}.mp4`,
  shortMeta: () => `${RAW}/short/short.json`,
  weekMeta: () => `${RAW}/week/week.json`,
  fog: L => `${RAW}/fog/fog_${L}.mp4`,
  fogMeta: () => `${RAW}/fog/fog.json`,
  mtn: L => `${RAW}/mountains/mountains_all_${L}.mp4`,
  mtnMeta: () => `${RAW}/mountains/mountains.json`,
  welcome: () => `${RAW}/main/assets/brand/welcome.png`,
  tempNow: L => `${RAW}/tempmap-live/temp_${L}.png`,
  tempMeta: () => `${RAW}/tempmap-live/temp_meta.json`,
  factNow: L => `${RAW}/tempmap-live/fact_${L}.png`,
  factMeta: () => `${RAW}/tempmap-live/fact_meta.json`,
};

export const T = {
  uz: {
    hello: n => `🌤 <b>Osmon ob-havo</b> · bosh menyu\n${n ? esc(n) + ', b' : 'B'}o‘limni tanlang:`, terr: { uz: '🇺🇿 O‘zbekiston', world: '🌍 Butun dunyo', europe: '🌍 Yevropa', asia: '🌏 Osiyo', eurasia: '🌐 Yevrosiyo' }, tnow: '🌡 Hozirgi havo harorati',
    layer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in va bulutlilik', wind: '💨 Shamol' }, weekly: '📅 Haftalik xaritalar', wk: '📅 Haftalik prognoz', wlayer: { temp: '🌡 Harorat', precip: '🌧 Yog‘in', cloud: '☁️ Bulutlilik', wind: '💨 Shamol' },
    per: { '72h': '🎬 72 soatlik prognoz', '7d': '🎬 7 kunlik prognoz', '14d': '🎬 14 kunlik prognoz' }, back: '⬅️ Orqaga', home: '🏠 Bosh menyu', today: '🌤 Bugungi ob-havo', lang: '🌐 Til · Язык',
    pickLayer: 'Nimani ko‘rsatay?', pickPer: 'Davrni tanlang:', pickW: 'Kalendar hafta (dushanba–yakshanba):', pickLang: 'Tilni tanlang:', langSet: '✅ Til: O‘zbekcha',
    none: '⏳ Bu prognoz hozircha tayyor emas. Birozdan keyin urinib ko‘ring.', week: 'Hafta', vcap: 'Video', src: 'ECMWF IFS · @osmon_obhavo',
    fog: '🌫 Tuman va ko‘rinish', mtn: '🏔 Tog‘larda ob-havo',
    m: { districts: '📍 Tumanlar bo‘yicha ob-havo', mtn: '⛰️ Tog‘larda ob-havo', favs: '⭐ Mening joylarim', notif: '🔔 Bildirishnomalar', settings: '⚙️ Sozlamalar', about: 'ℹ️ Xizmat haqida', admin: '🛡️ Administrator paneli' },
    welcome: n => `Assalomu alaykum, ${esc(n)}! 👋\nOsmon ob-havo — ECMWF IFS sonli modeli asosidagi ob-havo prognozlari: video, xaritalar, tuman va tog‘lar.`,
    gate: '📣 <b>@osmon_obhavo kanaliga obuna bo‘ling</b>\nBot prognozlari kanal obunachilari uchun ochiq. Obuna bo‘lgach, «Obunani tekshirish» tugmasini bosing.',
    gateNo: '❗ Obuna hali topilmadi. @osmon_obhavo kanaliga obuna bo‘ling va «Obunani tekshirish» tugmasini yana bosing.',
    gateErr: '⚠️ Telegram hozir obunani tekshirishga javob bermadi. Bir daqiqadan so‘ng qayta urinib ko‘ring.',
    paused: '⏸ Siz @osmon_obhavo kanalidan chiqdingiz — prognozlar va bildirishnomalar to‘xtatildi. Sozlamalaringiz saqlangan: qayta obuna bo‘lsangiz, hammasi tiklanadi.',
    goChan: '📣 Kanalga o‘tish', check: '🔄 Obunani tekshirish', thanks: '🎉 Obuna uchun rahmat!',
    soon: '🛠 <b>Bo‘lim tayyorlanmoqda</b>\n', distSoon: '«Tumanlar bo‘yicha ob-havo» — ECMWF IFS 0,1° asosidagi tuman markazlari prognozi. Bo‘lim namunalari tasdiqlashda; ishga tushgach, shu yerda viloyat va tumanni tanlaysiz.\n\nHozir mavjud: 🇺🇿 O‘zbekiston → bugungi ob-havo, haftalik prognoz, tuman, tog‘lar.',
    favEmpty: '⭐ <b>Mening joylarim</b>\nHozircha saqlangan joylar yo‘q. «Tumanlar bo‘yicha ob-havo» ishga tushgach, tuman kartasidagi «⭐ Saqlash» tugmasi bilan bir nechta joyni saqlab, asosiysini tanlaysiz.',
    tomorrow: '🌤 <b>Ertangi ob-havo</b>\nErtangi kun uchun alohida material hali chiqarilmayapti (tumanlar bo‘yicha prognoz bilan birga ishga tushadi). Hozir mavjud: bugungi ob-havo va haftalik prognoz.',
    settingsT: '⚙️ <b>Sozlamalar</b>', about: 'ℹ️ <b>Osmon ob-havo</b>\nECMWF IFS sonli modeli asosidagi ob-havo prognozlari: video, xaritalar, tuman, tog‘lar. Kanal: @osmon_obhavo.\n\n<i>Material Osmon tomonidan sonli meteorologik modellar asosida tayyorlangan.</i>',
    help: 'ℹ️ <b>Yordam</b>\n/start — bosh menyu\n/region — tumanlar bo‘yicha ob-havo\n/today — bugungi ob-havo\n/tomorrow — ertangi ob-havo\n/mountains — tog‘larda ob-havo\n/favorites — mening joylarim\n/notifications — bildirishnomalar\n/settings — sozlamalar\n/language — tilni almashtirish',
    oops: '⚠️ Nimadir xato ketdi. Menyuni qayta oching: /start', stale: '🔄 Menyu yangilandi — yangi menyu quyida.',
  },
  ru: {
    hello: n => `🌤 <b>Osmon ob-havo</b> · главное меню\n${n ? esc(n) + ', в' : 'В'}ыберите раздел:`, terr: { uz: '🇺🇿 Узбекистан', world: '🌍 Весь мир', europe: '🌍 Европа', asia: '🌏 Азия', eurasia: '🌐 Евразия' }, tnow: '🌡 Текущая температура',
    layer: { temp: '🌡 Температура', precip: '🌧 Осадки и облачность', wind: '💨 Ветер' }, weekly: '📅 Недельные карты', wk: '📅 Прогноз на неделю', wlayer: { temp: '🌡 Температура', precip: '🌧 Осадки', cloud: '☁️ Облачность', wind: '💨 Ветер' },
    per: { '72h': '🎬 Прогноз на 72 часа', '7d': '🎬 Прогноз на 7 дней', '14d': '🎬 Прогноз на 14 дней' }, back: '⬅️ Назад', home: '🏠 Главное меню', today: '🌤 Погода сегодня', lang: '🌐 Til · Язык',
    pickLayer: 'Что показать?', pickPer: 'Выберите период:', pickW: 'Календарная неделя (понедельник–воскресенье):', pickLang: 'Выберите язык:', langSet: '✅ Язык: русский',
    none: '⏳ Этот прогноз пока не готов. Попробуйте чуть позже.', week: 'Неделя', vcap: 'Видео', src: 'ECMWF IFS · @osmon_obhavo',
    fog: '🌫 Туман и видимость', mtn: '🏔 Погода в горах',
    m: { districts: '📍 Погода по районам', mtn: '⛰️ Погода в горах', favs: '⭐ Мои места', notif: '🔔 Уведомления', settings: '⚙️ Настройки', about: 'ℹ️ О сервисе', admin: '🛡️ Панель администратора' },
    welcome: n => `Здравствуйте, ${esc(n)}! 👋\nOsmon ob-havo — прогнозы погоды на основе численной модели ECMWF IFS: видео, карты, туман и горы.`,
    gate: '📣 <b>Подпишитесь на канал @osmon_obhavo</b>\nПрогнозы бота доступны подписчикам канала. После подписки нажмите «Проверить подписку».',
    gateNo: '❗ Подписка пока не найдена. Подпишитесь на @osmon_obhavo и нажмите «Проверить подписку» ещё раз.',
    gateErr: '⚠️ Telegram сейчас не ответил на проверку подписки. Попробуйте ещё раз через минуту.',
    paused: '⏸ Вы отписались от @osmon_obhavo — прогнозы и уведомления приостановлены. Ваши настройки сохранены: подпишитесь снова, и всё вернётся.',
    goChan: '📣 Перейти в канал', check: '🔄 Проверить подписку', thanks: '🎉 Спасибо за подписку!',
    soon: '🛠 <b>Раздел готовится</b>\n', distSoon: '«Погода по районам» — прогноз ECMWF IFS 0,1° для центров районов. Демонстрация раздела на согласовании; после запуска здесь вы выберете область и район.\n\nСейчас доступно: 🇺🇿 Узбекистан → погода сегодня, прогноз на неделю, туман, горы.',
    favEmpty: '⭐ <b>Мои места</b>\nСохранённых мест пока нет. После запуска «Погоды по районам» кнопкой «⭐ Сохранить» в карточке района можно будет сохранить несколько мест и выбрать основное.',
    tomorrow: '🌤 <b>Погода на завтра</b>\nОтдельный материал на завтра пока не выпускается (запускается вместе с прогнозом по районам). Сейчас доступны: погода сегодня и прогноз на неделю.',
    settingsT: '⚙️ <b>Настройки</b>', about: 'ℹ️ <b>Osmon ob-havo</b>\nПрогнозы погоды на основе численной модели ECMWF IFS: видео, карты, туман, горы. Канал: @osmon_obhavo.\n\n<i>Материал подготовлен Osmon на основе численных метеорологических моделей.</i>',
    help: 'ℹ️ <b>Помощь</b>\n/start — главное меню\n/region — погода по районам\n/today — погода на сегодня\n/tomorrow — погода на завтра\n/mountains — погода в горах\n/favorites — мои места\n/notifications — уведомления\n/settings — настройки\n/language — сменить язык',
    oops: '⚠️ Что-то пошло не так. Откройте меню заново: /start', stale: '🔄 Меню обновилось — новое меню ниже.',
  },
};

/* ---------- notifications: three groups of categories, territories ---------- */
export const CATS = { base: ['today', 'tomorrow', 'temp', 'precip', 'wind', 'week'], spec: ['fog', 'mtn', 'radar', 'air', 'agro', 'water', 'long'], warn: ['hazard'] };
export const ALLCATS = [...CATS.base, ...CATS.spec, ...CATS.warn];
export const LIVE = ['today', 'week', 'fog', 'mtn'];   // the categories the channel publishes today; the others are kept and start with their products
const CL = {
  ru: { today: 'Прогноз на сегодня', tomorrow: 'Прогноз на завтра', temp: 'Температура', precip: 'Осадки и облачность', wind: 'Ветер', week: 'Недельный прогноз',
    fog: 'Туман и видимость', mtn: 'Погода в горах', radar: 'Метеорадар', air: 'Качество воздуха', agro: 'Агропрогноз', water: 'Водные ресурсы', long: 'Месячные и сезонные', hazard: 'Опасные явления' },
  uz: { today: 'Bugungi prognoz', tomorrow: 'Ertangi prognoz', temp: 'Harorat', precip: 'Yog‘in va bulutlilik', wind: 'Shamol', week: 'Haftalik prognoz',
    fog: 'Tuman va ko‘rinish', mtn: 'Tog‘larda ob-havo', radar: 'Meteoradar', air: 'Havo sifati', agro: 'Agroprognoz', water: 'Suv resurslari', long: 'Oylik va mavsumiy', hazard: 'Xavfli hodisalar' },
};
const CI = { today: '🌤', tomorrow: '🌤', temp: '🌡', precip: '🌧', wind: '💨', week: '📅', fog: '🌫', mtn: '⛰️', radar: '📡', air: '🫁', agro: '🌾', water: '💧', long: '🗓', hazard: '⚠️' };
const GL = { ru: { base: '📰 Основные прогнозы', spec: '🔬 Специальные материалы', warn: '⚠️ Предупреждения' }, uz: { base: '📰 Asosiy prognozlar', spec: '🔬 Maxsus materiallar', warn: '⚠️ Ogohlantirishlar' } };
export const REGIONS = [   // the 14 territories of the first level (ids as in tools/geo)
  ['r0', 'Андижанская обл.', 'Andijon viloyati'], ['r1', 'Наманганская обл.', 'Namangan viloyati'], ['r2', 'Ферганская обл.', 'Farg‘ona viloyati'], ['r3', 'Каракалпакстан', 'Qoraqalpog‘iston'],
  ['r4', 'Хорезмская обл.', 'Xorazm viloyati'], ['r5', 'Навоийская обл.', 'Navoiy viloyati'], ['r6', 'Сурхандарьинская обл.', 'Surxondaryo viloyati'], ['r7', 'Самаркандская обл.', 'Samarqand viloyati'],
  ['r8', 'Ташкентская обл.', 'Toshkent viloyati'], ['r9', 'Сырдарьинская обл.', 'Sirdaryo viloyati'], ['r10', 'Джизакская обл.', 'Jizzax viloyati'], ['r11', 'Бухарская обл.', 'Buxoro viloyati'],
  ['r12', 'Кашкадарьинская обл.', 'Qashqadaryo viloyati'], ['r13', 'г. Ташкент', 'Toshkent shahri']];
export const TERRS = ['uz', 'world', 'europe', 'asia', 'mtn', ...REGIONS.map(r => r[0])];
const TL = { ru: { uz: '🇺🇿 Узбекистан', world: '🌍 Весь мир', europe: '🌍 Европа', asia: '🌏 Азия', eurasia: '🌐 Евразия', mtn: '⛰️ Горы' }, uz: { uz: '🇺🇿 O‘zbekiston', world: '🌍 Butun dunyo', europe: '🌍 Yevropa', asia: '🌏 Osiyo', eurasia: '🌐 Yevrosiyo', mtn: '⛰️ Tog‘lar' } };
const terrName = (t, L) => TL[L][t] || ((REGIONS.find(r => r[0] === t) || [])[L === 'ru' ? 1 : 2]) || t;
const NT = {
  ru: { head: '🔔 <b>Уведомления</b>\nВыберите материалы канала, о которых сообщать вам в бот. Отметки сохраняются сразу.\n<i>Уведомления приходят, пока вы подписаны на @osmon_obhavo.</i>',
    all1: '✅ Включить все', all0: '⛔ Отключить все', mine: '📋 Мои подписки', terr: '🗺 Территории', daily: '🕒 Ежедневный прогноз',
    terrHead: '🗺 <b>Территории уведомлений</b>\nНичего не отмечено — значит, все территории.', mineHead: '📋 <b>Мои подписки</b>', none: 'Подписок нет.', notLive: 'материалы пока не публикуются',
    hazard: '<i>Оценки Osmon по модели — не официальные штормовые предупреждения.</i>',
    dHead: h => `🕒 <b>Ежедневный прогноз</b>\nВремя доставки (Ташкент, UTC+5): <b>${h == null ? 'выключен' : hh(h)}</b>.\nПриходит прогноз для вашего основного места из «⭐ Мои места» (14 дней и погода на сегодня). Если место не выбрано — видео «Погода сегодня» по Узбекистану.`,
    off: '⛔ Выключить', deep: c => `🔔 Получать уведомления о публикациях «${c}»?\nДругие настройки не изменятся.`, yes: '✅ Да, подписаться', allN: '⚙️ Все уведомления',
    already: c => `✅ Вы уже получаете уведомления «${c}».`, done: c => `✅ Готово: уведомления «${c}» включены.`, newPost: '🔔 <b>Новая публикация:', see: '👁 Смотреть публикацию', setup: '⚙️ Настроить уведомления' },
  uz: { head: '🔔 <b>Bildirishnomalar</b>\nQaysi kanal materiallari haqida botga xabar berishni tanlang. Belgilar darhol saqlanadi.\n<i>Bildirishnomalar @osmon_obhavo kanaliga obuna bo‘lganingizda keladi.</i>',
    all1: '✅ Hammasini yoqish', all0: '⛔ Hammasini o‘chirish', mine: '📋 Obunalarim', terr: '🗺 Hududlar', daily: '🕒 Kundalik prognoz',
    terrHead: '🗺 <b>Bildirishnoma hududlari</b>\nHech narsa belgilanmasa — barcha hududlar.', mineHead: '📋 <b>Obunalarim</b>', none: 'Obunalar yo‘q.', notLive: 'materiallar hali chiqmayapti',
    hazard: '<i>Osmon model baholari — rasmiy bo‘ron ogohlantirishi emas.</i>',
    dHead: h => `🕒 <b>Kundalik prognoz</b>\nYetkazish vaqti (Toshkent, UTC+5): <b>${h == null ? 'o‘chirilgan' : hh(h)}</b>.\n«⭐ Mening joylarim»dagi asosiy joyingiz uchun prognoz keladi (14 kun va bugungi ob-havo). Joy tanlanmagan bo‘lsa — O‘zbekiston bo‘yicha «Bugungi ob-havo» videosi.`,
    off: '⛔ O‘chirish', deep: c => `🔔 «${c}» nashrlari haqida bildirishnoma olasizmi?\nBoshqa sozlamalar o‘zgarmaydi.`, yes: '✅ Ha, obuna bo‘lish', allN: '⚙️ Barcha bildirishnomalar',
    already: c => `✅ Siz «${c}» bildirishnomalarini allaqachon olasiz.`, done: c => `✅ Tayyor: «${c}» bildirishnomalari yoqildi.`, newPost: '🔔 <b>Yangi nashr:', see: '👁 Nashrni ko‘rish', setup: '⚙️ Bildirishnomalarni sozlash' },
};
export const DAILY_HOURS = [6, 7, 8, 9, 18, 20];
const hh = h => `${String(h).padStart(2, '0')}:00`;

// the greeting of /start (the owner's text, 23.12.2026), in the user's saved language
export const HELLO = {
  ru: n => `Здравствуйте, ${esc(n)}! 👋\nДобро пожаловать в Osmon — ваш персональный метеорологический помощник.\nВыберите интересующий раздел`,
  uz: n => `Assalomu alaykum, ${esc(n)}! 👋\nOsmon — sizning shaxsiy meteorologik yordamchingiz.\nKerakli bo‘limni tanlang`,
};

/* ---------- the menus ---------- */
const b = (text, data) => ({ text, callback_data: data });
const u = (text, url) => ({ text, url });
const nav = (L, back) => [b(T[L].back, back), b(T[L].home, `h:${L}`)];
export function menu(L, kind, terr, layer, o = {}) {
  const X = T[L];
  if (kind === 'main') return { text: X.hello(o.name), kb: [
    [b(X.terr.uz, `t:${L}:uz`), b(X.m.districts, `D:${L}`)], [b(X.terr.world, `t:${L}:world`), b(X.m.mtn, `m:${L}`)],
    [b(X.terr.europe, `t:${L}:europe`), b(X.terr.asia, `t:${L}:asia`)], [b(X.terr.eurasia, `t:${L}:eurasia`)], [b(X.m.favs, `F:${L}`), b(X.m.notif, `N:${L}`)],
    [b(X.m.settings, `S:${L}`), b(X.m.about, `I:${L}`)], ...(o.admin ? [[b(X.m.admin, 'A:home')]] : [])] };
  if (kind === 'terr') return terr === 'uz'
    ? { text: `<b>${X.terr[terr]}</b>\n${X.pickLayer}`, kb: [[b(X.today, `n:${L}`)], [b(X.wk, `k:${L}`)], [b(X.fog, `f:${L}`), b(X.mtn, `m:${L}`)],
      [b(X.wlayer.temp, `l:${L}:${terr}:temp`), b(X.wlayer.precip, `l:${L}:${terr}:precip`)], [b(X.wlayer.cloud, `l:${L}:${terr}:cloud`), b(X.wlayer.wind, `l:${L}:${terr}:wind`)], nav(L, `h:${L}`)] }
    : { text: `<b>${X.terr[terr]}</b>\n${X.pickLayer}`, kb: [   // the 7-day film at once (the owner, 24.12.2026)
      [b(X.wlayer.temp, `W:${L}:${terr}:temp`), b(X.wlayer.precip, `W:${L}:${terr}:precip`)],
      [b(X.wlayer.cloud, `W:${L}:${terr}:cloud`), b(X.wlayer.wind, `W:${L}:${terr}:wind`)], [b(X.weekly, `w:${L}:${terr}`)], nav(L, `h:${L}`)] };
  if (kind === 'layer') return { text: `<b>${X.terr[terr]} · ${(terr === 'uz' && ULAYERS.includes(layer) ? X.wlayer : X.layer)[layer]}</b>\n${X.pickPer}`, kb: [[b(X.per['72h'], `v:${L}:${terr}:${layer}:72h`)],
    [b(X.per['7d'], `v:${L}:${terr}:${layer}:7d`), b(X.per['14d'], `v:${L}:${terr}:${layer}:14d`)], nav(L, `t:${L}:${terr}`)] };
  if (kind === 'week') { const w = calWeek(); return { text: `<b>${X.terr[terr]} · ${X.weekly}</b>\n${X.pickW}\n📅 ${w.label}`,
    kb: [[b(X.wlayer.temp, `p:${L}:${terr}:temp`), b(X.wlayer.precip, `p:${L}:${terr}:precip`)], nav(L, `t:${L}:${terr}`)] }; }
  if (kind === 'lang') return { text: '🌐 Tilni tanlang · Выберите язык:', kb: [[b('🇺🇿 O‘zbekcha', 'L:uz'), b('🇷🇺 Русский', 'L:ru')]] };
  if (kind === 'gate') return { text: (o.note ? o.note + '\n\n' : '') + X.gate, kb: [[u(X.goChan, `https://t.me/${CHAN_USER}`)], [b(X.check, `c:${L}`)]] };
  if (kind === 'districts') return { text: X.soon + X.distSoon, kb: [[b(X.today, `n:${L}`), b(X.wk, `k:${L}`)], [b(X.fog, `f:${L}`), b(X.mtn, `m:${L}`)], nav(L, `h:${L}`)] };
  if (kind === 'favs') return { text: X.favEmpty, kb: [[b(X.m.districts, `D:${L}`)], nav(L, `h:${L}`)] };
  if (kind === 'tomorrow') return { text: X.tomorrow, kb: [[b(X.today, `n:${L}`), b(X.wk, `k:${L}`)], nav(L, `h:${L}`)] };
  if (kind === 'settings') return { text: X.settingsT, kb: [[b(X.lang, `g:${L}`), b(X.m.notif, `N:${L}`)], [b(NT[L].daily, `Nd:${L}`), b(X.m.favs, `F:${L}`)], nav(L, `h:${L}`)] };
  if (kind === 'about') return { text: X.about, kb: [[u(X.goChan, `https://t.me/${CHAN_USER}`)], nav(L, `h:${L}`)] };
  if (kind === 'help') return { text: X.help, kb: [nav(L, `h:${L}`)] };
}
const on = (P, c) => P.cats.includes(c);
export function notifMenu(L, kind, P, grp) {
  const N = NT[L], mark = c => `${on(P, c) ? '✅' : '⬜'} ${CL[L][c]}`, cnt = g => `${CATS[g].filter(c => on(P, c)).length}/${CATS[g].length}`;
  if (kind === 'home') return { text: N.head, kb: [
    [b(`${GL[L].base} · ${cnt('base')}`, `Ng:${L}:base`)], [b(`${GL[L].spec} · ${cnt('spec')}`, `Ng:${L}:spec`)], [b(`${GL[L].warn} · ${cnt('warn')}`, `Ng:${L}:warn`)],
    [b(N.terr, `Nr:${L}`), b(N.daily, `Nd:${L}`)], [b(N.all1, `Na:${L}:1`), b(N.all0, `Na:${L}:0`)], [b(N.mine, `Nm:${L}`)], nav(L, `h:${L}`)] };
  if (kind === 'group') { const cs = CATS[grp], rows = []; for (let i = 0; i < cs.length; i += 2) rows.push(cs.slice(i, i + 2).map(c => b(mark(c), `Nt:${L}:${c}`)));
    return { text: `${GL[L][grp]}\n${grp === 'warn' ? N.hazard : ''}`.trim(), kb: [...rows, nav(L, `N:${L}`)] }; }
  if (kind === 'terr') { const rows = []; for (let i = 0; i < TERRS.length; i += 2) rows.push(TERRS.slice(i, i + 2).map(t => b(`${P.terr.includes(t) ? '✅' : '⬜'} ${terrName(t, L)}`, `Nrt:${L}:${t}`)));
    return { text: N.terrHead, kb: [...rows, nav(L, `N:${L}`)] }; }
  if (kind === 'mine') { const cs = ALLCATS.filter(c => on(P, c));
    const lines = cs.map(c => `${CI[c]} ${CL[L][c]}${LIVE.includes(c) ? '' : ` — <i>${N.notLive}</i>`}`);
    const t = P.terr.length ? P.terr.map(x => terrName(x, L)).join(', ') : (L === 'ru' ? 'все' : 'barchasi');
    return { text: `${N.mineHead}\n${lines.join('\n') || N.none}\n\n🗺 ${t}\n🕒 ${P.dh == null ? '—' : hh(P.dh)}`, kb: [nav(L, `N:${L}`)] }; }
  if (kind === 'daily') return { text: N.dHead(P.dh), kb: [DAILY_HOURS.slice(0, 3).map(h => b(`${P.dh === h ? '✅ ' : ''}${hh(h)}`, `Ndh:${L}:${h}`)),
    DAILY_HOURS.slice(3).map(h => b(`${P.dh === h ? '✅ ' : ''}${hh(h)}`, `Ndh:${L}:${h}`)), [b(N.off, `Ndh:${L}:off`)], nav(L, `N:${L}`)] };
}

/* ---------- the calendar week: Monday–Sunday, the next whole week ---------- */
export function calWeek(now = new Date()) {
  const loc = new Date(now.getTime() + 5 * 3600e3), d = new Date(Date.UTC(loc.getUTCFullYear(), loc.getUTCMonth(), loc.getUTCDate()));
  const dow = (d.getUTCDay() + 6) % 7, mon = new Date(d.getTime() + (7 - dow) * 864e5), sun = new Date(mon.getTime() + 6 * 864e5);
  const f = x => `${String(x.getUTCDate()).padStart(2, '0')}.${String(x.getUTCMonth() + 1).padStart(2, '0')}.${x.getUTCFullYear()}`;
  return { monday: mon.toISOString().slice(0, 10), sunday: sun.toISOString().slice(0, 10), label: `${f(mon)}–${f(sun)}` };
}

/* ---------- Telegram, D1 ---------- */
async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null);
  return r ? r.json().catch(() => ({ ok: false })) : { ok: false, description: 'network' };
}
// The schema: the tables of the old bot are kept as they are (users, daily, uses, searches … — the history the admin panel reads);
// new tables are added; columns are added only if missing. Once per worker instance.
const TABLES = new WeakMap();   // per database binding
const SCHEMA = [
  'CREATE TABLE IF NOT EXISTS osmon_lang (chat_id INTEGER PRIMARY KEY, lang TEXT)',
  'CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)',
  'CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, lang TEXT, mode TEXT, name TEXT, seen TEXT)',
  'CREATE TABLE IF NOT EXISTS daily (day TEXT, chat_id INTEGER, PRIMARY KEY (day, chat_id))',
  'CREATE TABLE IF NOT EXISTS uses (day TEXT, k TEXT, n INTEGER, PRIMARY KEY (day, k))',
  'CREATE TABLE IF NOT EXISTS searches (day TEXT, q TEXT, found INTEGER, n INTEGER, PRIMARY KEY (day, q))',
  'CREATE TABLE IF NOT EXISTS prefs (chat_id INTEGER PRIMARY KEY, cats TEXT, terr TEXT, dh INTEGER, dlast TEXT, upd TEXT)',
  'CREATE TABLE IF NOT EXISTS favs (chat_id INTEGER, pid TEXT, main INTEGER, added TEXT, PRIMARY KEY (chat_id, pid))',
  'CREATE TABLE IF NOT EXISTS outq (id INTEGER PRIMARY KEY AUTOINCREMENT, dedup TEXT UNIQUE, chat_id INTEGER, kind TEXT, body TEXT, made TEXT, sent TEXT, err TEXT)',
  'CREATE TABLE IF NOT EXISTS errlog (id INTEGER PRIMARY KEY AUTOINCREMENT, t TEXT, src TEXT, msg TEXT)',
];
const USER_COLS = ['region TEXT', 'username TEXT', 'first TEXT', 'sub_ok INTEGER', 'sub_at TEXT', 'sub_chk TEXT', 'rk INTEGER', 'blocked INTEGER', 'left_at TEXT'];
function tables(env) {
  if (TABLES.has(env.DB)) return TABLES.get(env.DB);
  const p = (async () => {
    for (const q of SCHEMA) await env.DB.prepare(q).run();
    const have = new Set(((await env.DB.prepare('PRAGMA table_info(users)').all().catch(() => ({ results: [] }))).results || []).map(c => c.name));
    for (const c of USER_COLS) if (!have.has(c.split(' ')[0])) await env.DB.prepare(`ALTER TABLE users ADD COLUMN ${c}`).run().catch(() => {});
  })().catch(e => { TABLES.delete(env.DB); throw e; });
  TABLES.set(env.DB, p); return p;
}
async function q1(env, sql, ...a) { try { await tables(env); return await env.DB.prepare(sql).bind(...a).first(); } catch (e) { return null; } }
async function qa(env, sql, ...a) { try { await tables(env); return ((await env.DB.prepare(sql).bind(...a).all()) || {}).results || []; } catch (e) { return null; } }
async function qr(env, sql, ...a) { try { await tables(env); await env.DB.prepare(sql).bind(...a).run(); return true; } catch (e) { return false; } }
async function getLang(env, chat, from) {
  const r = await q1(env, 'SELECT lang FROM osmon_lang WHERE chat_id = ?1', chat);
  if (r && LANGS.includes(r.lang)) return r.lang; if (r) return null;
  const c = (from && from.language_code || '').slice(0, 2); return c === 'uz' ? 'uz' : 'ru';
}
async function known(env, chat) {   // a user of the earlier bot keeps his language: it is taken from users.lang, never asked again
  if (await q1(env, 'SELECT lang FROM osmon_lang WHERE chat_id = ?1', chat)) return true;
  const u = await q1(env, 'SELECT lang FROM users WHERE chat_id = ?1', chat);
  if (u && LANGS.includes(u.lang)) { await qr(env, 'INSERT OR IGNORE INTO osmon_lang (chat_id, lang) VALUES (?1, ?2)', chat, u.lang); return true; }
  return false;
}
async function setLang(env, chat, L) {
  await qr(env, 'INSERT INTO osmon_lang (chat_id, lang) VALUES (?1, ?2) ON CONFLICT(chat_id) DO UPDATE SET lang = ?2', chat, L);
  await qr(env, 'UPDATE users SET lang = ?2 WHERE chat_id = ?1', chat, L);
}
async function exists(url) { const r = await fetch(url, { method: 'HEAD' }).catch(() => null); return !!(r && r.ok); }
async function kv(env, k, v) {
  if (v === undefined) { const r = await q1(env, 'SELECT v FROM meta WHERE k = ?1', k); return r ? r.v : null; }
  await qr(env, 'INSERT OR REPLACE INTO meta (k, v) VALUES (?1, ?2)', k, v);
}
const iso = (t = Date.now()) => new Date(t).toISOString();
const tday = now => new Date(now + TZ * 3600e3).toISOString().slice(0, 10);
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
async function logErr(env, src, e) {
  const msg = String((e && (e.stack || e.message)) || e).slice(0, 600); console.log('err', src, msg);
  await qr(env, 'INSERT INTO errlog (t, src, msg) VALUES (?1, ?2, ?3)', iso(), src, msg);
}

async function show(env, chat, L, m, edit) {
  const body = { chat_id: chat, text: m.text, parse_mode: 'HTML', reply_markup: { inline_keyboard: m.kb }, disable_web_page_preview: true };
  if (edit) { const r = await tg(env, 'editMessageText', { ...body, message_id: edit }); if (r.ok || /not modified/.test(r.description || '')) return r; }
  return tg(env, 'sendMessage', body);
}
// the caption of a film: what it is, the model and ITS run (a failed rebuild keeps the previous films, so the date is always the films' own)
export function filmCaption(L, layer, per, M) {
  const X = T[L], head = `<b>${X.terr.uz} · ${X.wlayer[layer].replace(/^\S+\s/, '')} · ${X.per[per].replace('🎬 ', '')}</b>`;
  if (!M || !M.run) return `${head}\n<i>${X.src}</i>`;
  const r = Date.parse(M.run), d = new Date(r), res = M.res === '0p25' ? '0,25°' : '0,1°';
  const run = L === 'ru' ? `прогон ${d.getUTCDate()} ${DATE.ru[d.getUTCMonth()]} ${String(d.getUTCHours()).padStart(2, '0')} UTC`
    : `hisob ${d.getUTCDate()}-${DATE.uz[d.getUTCMonth()]} ${String(d.getUTCHours()).padStart(2, '0')} UTC`;
  void run; return `${head}\n<i>ECMWF IFS ${res}</i>\n📣 @${CHAN_USER} · 🤖 @${BOT_USER}`;
}
// the bot's reply under a film: the full text written at the build from the film's own data, in the user's language only
// (video.json films[].captions[L], checked at the build); a set built before that, or a text that failed its check, keeps the short caption
export function botFilmText(L, M, layer, per, short, now = Date.now()) {
  const f = M && (M.films || []).find(x => x.kind === layer && x.per === per);
  let c = noRun(f && f.captions && f.captions[L] && !((f.captions_problems || {})[L] || []).length ? f.captions[L] : short);
  if (c !== noRun(short) && M.run && now - Date.parse(M.run) > 24 * 3600e3) {
    const r = new Date(Date.parse(M.run)), h = String(r.getUTCHours()).padStart(2, '0');
    const n = L === 'ru' ? `\n\n<i>⏳ Новый прогон ECMWF задерживается: использован прогон ${r.getUTCDate()} ${DATE.ru[r.getUTCMonth()]} ${h} UTC</i>` : `\n\n<i>⏳ Yangi ECMWF hisobi kechikmoqda: ${r.getUTCDate()}-${DATE.uz[r.getUTCMonth()]} ${h} UTC hisobi ishlatildi</i>`;
    if (tgLen(c + n) <= 1024) c += n;
  }
  return c;
}
export async function sendFilm(env, chat, L, terr, layer, per) {
  tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' });
  if (terr === 'uz') {
    const M = await getJson(FILES.filmMeta()), p = layer === 'fog' ? '48h' : per;
    const cap = botFilmText(L, M, layer, p, layer === 'fog' ? fogCap(L, M) : filmCaption(L, layer, per, M));
    return media(env, chat, L, 'video', FILES.film(layer, p), cap, layer === 'fog' ? `t:${L}:uz` : `l:${L}:uz:${layer}`, M ? `${M.run}_${M.made}` : undefined);
  }
  const M = await getJson(FILES.wmeta(terr)), X = T[L];
  const head = `<b>${X.terr[terr]} · ${X.wlayer[layer].replace(/^\S+\s/, '')} · ${X.per['7d'].replace('🎬 ', '')}</b>`;
  const short = M && M.run ? `${head}\n<i>ECMWF IFS 0,25°</i>\n📣 @${CHAN_USER} · 🤖 @${BOT_USER}` : `${head}\n<i>${X.src}</i>`;
  return media(env, chat, L, 'video', FILES.wfilm(terr, layer, L), botFilmText(L, M, layer, '7d', short), `t:${L}:${terr}`, M ? `${M.run}_${M.made}` : undefined);
}
const fogCap = (L, M) => `<b>${T[L].terr.uz} · ${L === 'uz' ? 'Tuman va ko‘rinish' : 'Туман и видимость'}</b>\n<i>${L === 'uz' ? 'Ko‘rinish — model ma’lumotlari bo‘yicha diagnostik baho, kuzatuv emas' : 'Видимость — диагностическая оценка по данным модели, не наблюдения'}</i>` +
  (M && M.run ? `\n<i>ECMWF IFS ${M.res === '0p25' ? '0,25°' : '0,1°'}</i>` : '') + `\n📣 @${CHAN_USER} · 🤖 @${BOT_USER}`;
async function media(env, chat, L, kind, url, caption, back, ver) {
  const X = T[L], kb = { inline_keyboard: [nav(L, back)] }, m = kind === 'photo' ? 'sendPhoto' : 'sendVideo', extra = kind === 'video' ? { supports_streaming: true } : {};
  ver = ver || String(Math.floor(Date.now() / 1800e3));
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
// The information block — the owner's text, word for word — goes under EVERY post, as a (collapsed) quote, inside the caption itself:
// one message, never a second post. Telegram allows 1024 characters in a caption; if the comment would not fit, its last sentences go, never the block.
export const SRC_SHORT = 'ECMWF IFS 0.25° (Open-Meteo)';
export const INFO = {
  uz: src => `ℹ️ Manba: ${src}. Osmon ob havo — mustaqil axborot loyihasi. Ma’lumotlar sonli meteorologik modellar asosida tayyorlangan. Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.`,
  ru: src => `ℹ️ Источник: ${src}. Osmon ob havo — независимый информационный проект. Данные подготовлены на основе численных метеорологических моделей. За достоверной информацией обращайтесь в Узгидромет.`,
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
// The channel album (22.12.2026): the bot posts it, as it always did (its own token and schedule) — ONE album, Uzbek first, Russian second,
// the comment in both languages under it, only when both films are built, once per period (D1 meta «short_post_<date>_<day|night>»); then a copy to the owner.
// If GitHub ever posts it itself (the TELEGRAM_BOT_TOKEN secret in post_channel.py), short.json says posted=true and the bot only sends the owner's copy: never a double.
// The channel's windows (23.12.2026, after GitHub started an evening build at 00:15): the DAY film goes out only 05:00–13:00 and the NIGHT film
// only 16:00–24:00 Tashkent time. A build that lands outside its window still updates the bot, but is not posted (a late post is worse than none).
export function inWindow(night, now = Date.now()) { const h = new Date(now + 5 * 3600e3).getUTCHours(); return night ? h >= 16 : h >= 5 && h < 13; }
export async function postShort(env, now = Date.now()) {
  const M = await shortMeta(); if (!M || !M.ok || M.sample || !M.key || !M.files || !M.files.uz || !M.files.ru || !M.comment || !M.comment.uz || !M.comment.ru) return 'not ready';
  if (now - Date.parse(M.made) > 8 * 3600e3) return 'old';
  // «posted» written by an old GitHub run counts only if that post was made inside the period's window (25.12: the night post at 12:20)
  if (M.posted && M.posted_at && !inWindow(!!M.night, Date.parse(M.posted_at))) M.posted = false;
  if (!M.posted && !inWindow(!!M.night, now)) return 'outside window';
  const v = Math.floor(Date.parse(M.made) / 1000);
  if ((await kv(env, 'post_off_short')) === '1') return 'paused';
  const media = ['uz', 'ru'].map((L, i) => ({ type: 'video', media: `${FILES.short(L)}?v=${v}`, supports_streaming: true, width: 1080, height: 1920, ...(i ? {} : { caption: addLink(capBoth(M.comment), 'today'), parse_mode: 'HTML' }) }));
  const pk = 'short_post_w_' + M.key;   // «_w_»: posts made inside the windows (the 00:15 post of 23.12 does not block that morning's)
  const was = await kv(env, pk);   // a post made OUTSIDE its period's window (25.12: the night post at 12:20 from a late GitHub run) does not block the right one
  const blocks = !!was && (was === 'sending' || isNaN(Date.parse(was)) || inWindow(!!M.night, Date.parse(was)));
  if (!M.posted && !blocks) {
    if (!(await exists(FILES.short('uz'))) || !(await exists(FILES.short('ru')))) return 'files missing';
    await kv(env, pk, 'sending'); const r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media });
    if (!r.ok) { await kv(env, pk, ''); console.log('channel', r.description); return 'error: ' + r.description; }
    await kv(env, pk, new Date(now).toISOString()); await kv(env, 'msg_' + pk.replace('short_post_w_', 'short_'), JSON.stringify(msgIds(r)));
    await notifyPost(env, { cat: 'today', pk, mid: firstId(r), terr: 'uz', at: now, text: { uz: short(M.comment.uz.text), ru: short(M.comment.ru.text) } }).catch(e => logErr(env, 'notify short', e));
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
  { id: 'mountains', wf: 'mountains.yml', at: [8, 0], inputs: { branch: 'mountains' } },
  { id: 'districts_00', wf: 'districts.yml', at: [14, 50], inputs: { force: 'no' } },   // «Погода по районам»: the 00 UTC run (0.1° published ≈ 14:35 Tashkent)
  { id: 'districts_12', wf: 'districts.yml', at: [2, 50], inputs: { force: 'no' } },
];
export function due(job, now = Date.now()) {   // inside the hour after its time, Tashkent
  const t = new Date(now + 5 * 3600e3), m = t.getUTCHours() * 60 + t.getUTCMinutes(), at = job.at[0] * 60 + job.at[1];
  return m >= at && m < at + 60 ? t.toISOString().slice(0, 10) : null;
}
export async function dispatch(env, now = Date.now()) {
  const tok = env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN; if (!tok) return 'no token';   // an older token of the bot, if it already has one
  const out = [];
  for (const j0 of JOBS) {
    if ((await kv(env, `job_off_${j0.id}`)) === '1') continue;   // paused in the admin panel
    const o = await kv(env, `job_at_${j0.id}`), j = o && /^\d\d:\d\d$/.test(o) ? { ...j0, at: o.split(':').map(Number) } : j0;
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
  if ((await kv(env, 'post_off_week')) === '1') return 'paused';
  const pk = 'week_post_' + J.monday; if (await kv(env, pk)) return 'already';
  const urls = weekUrls(J, 'uz'); for (const u of urls) if (!(await exists(u))) return 'files missing';   // the channel: the 3 Uzbek maps only, the caption in both languages (owner, 23.12)
  await kv(env, pk, 'sending');
  const v = Math.floor(Date.parse(J.made) / 1000), r = await tg(env, 'sendMediaGroup', { chat_id: CHAN, media: urls.map((u, i) => ({ type: 'photo', media: `${u}?v=${v}`, ...(i ? {} : { caption: addLink(J.caption, 'week'), parse_mode: 'HTML' }) })) });
  if (!r.ok) { await kv(env, pk, ''); console.log('week channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date().toISOString()); await kv(env, 'msg_week_' + J.monday, JSON.stringify(msgIds(r)));
  await notifyPost(env, { cat: 'week', pk, mid: firstId(r), terr: 'uz', at: Date.now(), text: J.caption_one ? { uz: short(J.caption_one.uz), ru: short(J.caption_one.ru) } : null }).catch(e => logErr(env, 'notify week', e));
  return 'posted';
}

/* ---------- fog (08:00 and 20:00) and the mountains (09:00), approved 23.12.2026 ---------- */
// Both are built on GitHub (fog.yml, mountains.yml — the bot starts them, JOBS) from ECMWF IFS 0.1° and posted here, in their windows only:
// fog 08:00–10:00 (the morning period) and 20:00–22:00 (the night); the mountains 09:00–11:00. One post each: the Uzbek and the Russian film
// as one album with the analysis in both languages under it; no fog → a short text, no empty film. A build that is not this period's is never
// posted as new (fog.json's key = date_am|pm; mountains.json's today). If nothing is ready by the window's end, the owner is told once.
// a stray NaN / Infinity (not JSON) must not hide the whole file — the film texts were lost that way on 29.12.2026
async function getJson(url) { const r = await fetch(`${url}?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null); if (!r || !r.ok) return null; if (typeof r.text !== 'function') return r.json().catch(() => null); const t = await r.text().catch(() => null); if (t == null) return null; try { return JSON.parse(t); } catch { try { return JSON.parse(t.replace(/:\s*-?(NaN|Infinity)\b/g, ': null')); } catch { return null; } } }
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
  if ((await kv(env, 'post_off_fog')) === '1') return 'paused';
  const key = `${tday(now)}_${slot}`, pk = 'fog_post_' + key; if (await kv(env, pk)) return 'already';
  const M = await getJson(FILES.fogMeta());
  if (!M || M.demo || M.key !== key || !M.caption) {   // not this period's build: wait; at the window's last half hour, tell the owner
    if (new Date(now + 5 * 3600e3).getUTCHours() % 2 === 1 && new Date(now + 5 * 3600e3).getUTCMinutes() >= 30) await late(env, 'fog_late_' + key, `⚠️ <b>Туман</b> (${slot === 'am' ? '08:00' : '20:00'}): сборка этого периода не готова — пост не опубликован.`);
    return 'not ready';
  }
  await kv(env, pk, 'sending'); const v = Math.floor(Date.parse(M.made) / 1000);
  // the new 48-hour fog film (the owner, 24.12.2026) with this period's text, when its run is fresh; otherwise the earlier product
  const F = await getJson(FILES.filmMeta()), nf = F && F.run && now - Date.parse(F.run) < 36 * 3600e3 && (F.films || []).some(x => x.kind === 'fog') && await exists(FILES.film('fog', '48h'));
  const r = nf ? await tg(env, 'sendVideo', { chat_id: CHAN, video: `${FILES.film('fog', '48h')}?v=${encodeURIComponent(F.run + '_' + F.made)}`, caption: addLink(M.caption, 'fog'), parse_mode: 'HTML', supports_streaming: true })
    : M.fog ? await sendFilms(env, CHAN, ['uz', 'ru'].map(L => `${FILES.fog(L)}?v=${v}`), addLink(M.caption, 'fog'))
    : await tg(env, 'sendMessage', { chat_id: CHAN, text: addLink(M.caption, 'fog', 4096), parse_mode: 'HTML', disable_web_page_preview: true });   // no fog: a short text, no empty film
  if (!r.ok) { await kv(env, pk, ''); console.log('fog channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date(now).toISOString()); await kv(env, 'msg_fog_' + key, JSON.stringify(msgIds(r)));
  await notifyPost(env, { cat: 'fog', pk, mid: firstId(r), terr: 'uz', at: now, text: M.caption_one ? { uz: short(M.caption_one.uz), ru: short(M.caption_one.ru) } : null }).catch(e => logErr(env, 'notify fog', e));
  const admin = await kv(env, 'admin');
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🛰 <b>Туман</b> · ${slot === 'am' ? 'утро' : 'вечер'} ${esc(tday(now))}\n• Данные: ECMWF IFS 0,1°, прогон ${utc(M.run)}${M.method && /estimate/.test(M.method) ? ' (видимость — расчётная оценка)' : ''}\n• ${M.fog ? `Зон тумана: ${(M.zones || []).length} — видео в канале ✓` : 'Тумана нет — текст в канале ✓'}` });
  return 'posted';
}
/* ---------- the temperature map (approved 24.12.2026): 08:30 and 20:30, the 08:00 / 20:00 map, one photo (Uzbek) ---------- */
// Posted only when the map's valid time is this slot's (today 08:00 or 20:00 Tashkent): an older map is never posted as new; once per slot.
// three posts a day (the owner, 24.12.2026): the 08:00, 14:00 and 20:00 observations, at 08:30, 14:30 and 20:30 (each window 1.5 h)
export const TEMP_SLOTS = [8, 14, 20];
export function tempSlot(now = Date.now()) { const t = new Date(now + 5 * 3600e3), m = t.getUTCHours() * 60 + t.getUTCMinutes(); for (const h of TEMP_SLOTS) if (m >= h * 60 + 30 && m < h * 60 + 120) return h; return null; }
// the caption lists all 14 centres (the owner, 24.12.2026), in the car-plate order, both languages; a centre without a value is left out
const TC_ORDER = ['tc', 'to', 'si', 'ji', 'sa', 'fe', 'na', 'an', 'qa', 'su', 'bu', 'nv', 'xo', 'qq'];
const TC_NAME = {
  uz: { tc: 'Toshkent', to: 'Nurafshon', si: 'Guliston', ji: 'Jizzax', sa: 'Samarqand', fe: 'Farg‘ona', na: 'Namangan', an: 'Andijon', qa: 'Qarshi', su: 'Termiz', bu: 'Buxoro', nv: 'Navoiy', xo: 'Urganch', qq: 'Nukus' },
  ru: { tc: 'Ташкент', to: 'Нурафшан', si: 'Гулистан', ji: 'Джизак', sa: 'Самарканд', fe: 'Фергана', na: 'Наманган', an: 'Андижан', qa: 'Карши', su: 'Термез', bu: 'Бухара', nv: 'Навои', xo: 'Ургенч', qq: 'Нукус' },
};
// The caption (the owner's format, 24.12.2026 10:35), the same at 08:30, 14:30 and 20:30: Uzbek; the full weekday and month; all 14
// territories in the car-plate order (no codes), full names, ONE <blockquote>; each value bold, one decimal, always signed, «°C»;
// «Ma’lumot yo‘q» where no station reported (the territory stays); then the lowest and the highest observed value; the sources; no adjectives.
const TC_TERR = { tc: 'Toshkent shahri', to: 'Toshkent viloyati', si: 'Sirdaryo viloyati', ji: 'Jizzax viloyati', sa: 'Samarqand viloyati',
  fe: 'Farg‘ona viloyati', na: 'Namangan viloyati', an: 'Andijon viloyati', qa: 'Qashqadaryo viloyati', su: 'Surxondaryo viloyati', bu: 'Buxoro viloyati',
  nv: 'Navoiy viloyati', xo: 'Xorazm viloyati', qq: 'Qoraqalpog‘iston Respublikasi' };
const TC_LOC = { tc: 'Toshkentda', to: 'Toshkent viloyatida', si: 'Gulistonda', ji: 'Jizzaxda', sa: 'Samarqandda', fe: 'Farg‘onada', na: 'Namanganda', an: 'Andijonda',
  qa: 'Qarshida', su: 'Termizda', bu: 'Buxoroda', nv: 'Navoiyda', xo: 'Urganchda', qq: 'Nukusda' };
const TC_WD = ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'];
const tdec = v => { const r = Math.round(v * 10) / 10; return (r > 0 ? '+' : r < 0 ? '−' : '±') + Math.abs(r).toFixed(1).replace('.', ',') + '°C'; };   // always signed
const tdeg = v => { const r = Math.round(v); return r > 0 ? `+${r}°` : r < 0 ? `−${-r}°` : '0°'; };
export function tempCaption(M) {
  const v = Object.fromEntries(Object.entries(M.obs || {}).filter(([, o]) => o && o.t != null).map(([k, o]) => [k, Math.round(o.t * 10) / 10]));
  const d = new Date(Date.parse(M.valid) + 5 * 3600e3), MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
  const hh = String(d.getUTCHours()).padStart(2, '0') + ':00', ks = TC_ORDER.filter(k => v[k] != null);
  const lo = ks.reduce((a, k) => (a == null || v[k] < v[a] ? k : a), null), hi = ks.reduce((a, k) => (a == null || v[k] > v[a] ? k : a), null);
  return `🌡 <b>O‘zbekistonda havo harorati</b>\n📅 ${d.getUTCDate()}-${MU[d.getUTCMonth()]}, ${TC_WD[d.getUTCDay()]}\n🕗 Soat ${hh} holatiga\n` +
    `<blockquote>${TC_ORDER.map(k => `${TC_TERR[k]}: ${v[k] != null ? `<b>${tdec(v[k])}</b>` : 'Ma’lumot yo‘q'}`).join('\n')}</blockquote>\n` +
    (lo ? `❄️ Eng past harorat — ${TC_LOC[lo]}: <b>${tdec(v[lo])}</b>\n🌡 Eng yuqori harorat — ${TC_LOC[hi]}: <b>${tdec(v[hi])}</b>\n` : '') +
    `\nManba: meteostansiyalar (xalqaro ochiq ma’lumotlar). Xarita: ECMWF IFS ${M.res === '0p25' ? '0,25°' : '0,1°'}.\n<i>Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.</i>\n📣 @osmon_obhavo\n🤖 @ObHavo_ECMWF_bot`;
}
// once: today's 08:00 post gets the new caption too (edited in place, the picture stays)
export async function tempRecaption(env, day = '2026-12-24', slot = 8) {
  const fk = `temp_recap2_${day}_${slot}`; if (await kv(env, fk)) return 'done';
  const ids = JSON.parse((await kv(env, `msg_temp_${day}_${slot}`)) || '[]'); if (!ids.length || !(await kv(env, `temp_fix2_${day}_${slot}`))) return 'nothing yet';
  const M = await getJson(FILES.factMeta()); if (!M || !M.obs) return 'no map';
  const r = await tg(env, 'editMessageCaption', { chat_id: CHAN, message_id: ids[0], caption: tempCaption(M), parse_mode: 'HTML' });
  await kv(env, fk, r.ok || /not modified/.test(r.description || '') ? new Date().toISOString() : ''); return r.ok ? 'recaptioned' : r.description;
}
// The owner (24.12.2026 10:14): «замени пост, который ты уже опубликовал» — the 08:30 post of 24.12 (the old model-map album) is EDITED in
// place into the new post: its first photo becomes the station map with the new caption; a second photo of that album (the Russian map) is
// replaced by the Russian station map, never deleted (deleting channel posts is the owner's). Once, when the 08:00 station map exists.
export async function tempReplace(env, day = '2026-12-24', slot = 8) {
  const fk = `temp_fix2_${day}_${slot}`; if (await kv(env, fk)) return 'done';   // fix2: once more with the gold border and Tashkent region (24.12 10:57)
  const M = await getJson(FILES.factMeta()), want = new Date(Date.parse(`${day}T${String(slot).padStart(2, '0')}:00:00Z`) - 5 * 3600e3).toISOString().slice(0, 16) + 'Z';
  if (!M || M.valid !== want || !M.obs) return 'map not ready';
  const ids = JSON.parse((await kv(env, `msg_temp_${day}_${slot}`)) || '[]'), v = Math.floor(Date.parse(M.made) / 1000), cap = tempCaption(M), admin = await kv(env, 'admin');
  await kv(env, fk, 'working'); const out = [];
  if (!ids.length) {   // the 08:30 post did not go out: publish the new one now, once
    const r = await tg(env, 'sendPhoto', { chat_id: CHAN, photo: `${FILES.factNow('uz')}?v=${v}`, caption: cap, parse_mode: 'HTML' });
    if (!r.ok) { await kv(env, fk, ''); return 'error: ' + r.description; }
    await kv(env, `temp_post_${day}_${slot}`, new Date().toISOString()); await kv(env, `msg_temp_${day}_${slot}`, JSON.stringify(msgIds(r))); out.push('posted new');
  } else {
    for (let i = 0; i < ids.length; i++) {
      const L = i === 0 ? 'uz' : 'ru', media = { type: 'photo', media: `${FILES.factNow(L)}?v=${v}`, ...(i === 0 ? { caption: cap, parse_mode: 'HTML' } : {}) };
      const r = await tg(env, 'editMessageMedia', { chat_id: CHAN, message_id: ids[i], media });
      out.push(`${ids[i]}: ${r.ok ? 'replaced' : r.description}`);
    }
  }
  await kv(env, fk, new Date().toISOString());
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🌡 <b>Пост с температурой ${esc(day)} ${slot}:00 заменён</b>\n• ${esc(out.join('\n• '))}${ids.length > 1 ? '\n• Второе фото альбома (русская карта) тоже заменено новой картой; удалить его можете вы — я посты не удаляю.' : ''}` });
  return out.join(', ');
}
// ---------- the films in the channel (the owner's schedule, 24.12.2026), Tashkent time, every day, strictly in this order ----------
// Uzbekistan 72 h: 09:00 cloud · 09:40 temperature · 10:20 precipitation. World 7 days: 11:00 temperature · 11:20 precipitation; Europe
// 11:40 / 12:00 (Sunday 11:55); Asia 12:20 / 12:40. Sunday also Uzbekistan 14 days: 12:00 precipitation, 12:02 temperature.
// One Uzbek film per post; the caption first Uzbek, then Russian, written from the film's own data (video.json «sum»). A post is sent once,
// only inside its 18-minute window and only while its ECMWF run is at most 36 h old (a rebuild of an old run never counts as fresh).
// The world / Europe / Asia posts start only after the owner switches them on (admin: «Публикации»), as they are still being finished.
export const FILM_PLAN = [
  { id: 'uz_cloud', terr: 'uz', layer: 'cloud', per: '72h', h: 9, m: 0 }, { id: 'uz_temp', terr: 'uz', layer: 'temp', per: '72h', h: 9, m: 40 },
  { id: 'uz_precip', terr: 'uz', layer: 'precip', per: '72h', h: 10, m: 20 },
  { id: 'world_temp', terr: 'world', layer: 'temp', per: '7d', h: 11, m: 0 }, { id: 'world_precip', terr: 'world', layer: 'precip', per: '7d', h: 11, m: 20 },
  { id: 'europe_temp', terr: 'europe', layer: 'temp', per: '7d', h: 11, m: 40 },
  { id: 'europe_precip_sun', terr: 'europe', layer: 'precip', per: '7d', h: 11, m: 55, sun: true }, { id: 'europe_precip', terr: 'europe', layer: 'precip', per: '7d', h: 12, m: 0, sun: false },
  { id: 'uz_precip_14d', terr: 'uz', layer: 'precip', per: '14d', h: 12, m: 0, sun: true }, { id: 'uz_temp_14d', terr: 'uz', layer: 'temp', per: '14d', h: 12, m: 2, sun: true },
  { id: 'asia_temp', terr: 'asia', layer: 'temp', per: '7d', h: 12, m: 20 }, { id: 'asia_precip', terr: 'asia', layer: 'precip', per: '7d', h: 12, m: 40 }];
export const FILM_POSTS = FILM_PLAN;   // (kept name)
export const FILM_CRON = '2,55 6,7 * * *';   // wrangler.toml: 11:55 / 12:02 Tashkent (and 11:02 / 12:55, harmless) — the posts off the :00/:20/:40 grid
const FILM_ICON = { cloud: '☁️', temp: '🌡', precip: '🌧', fog: '🌫', wind: '💨' };
const FILM_NAME = { uz: { cloud: 'bulutlilik', temp: 'havo harorati', precip: 'yog‘in', fog: 'tuman va ko‘rinish', wind: 'yer sathidagi shamol' }, ru: { cloud: 'облачности', temp: 'температуры воздуха', precip: 'осадков', fog: 'тумана и видимости', wind: 'приземного ветра' } };
const PER_UZ = { '48h': '48 soatlik', '72h': '72 soatlik', '7d': '7 kunlik', '14d': '14 kunlik' }, PER_RU = { '48h': 'на 48 часов', '72h': 'на 72 часа', '7d': 'на 7 дней', '14d': 'на 14 дней' };
const TERR_N = { uz: { uz: 'O‘zbekiston', world: 'Butun dunyo', europe: 'Yevropa', asia: 'Osiyo', eurasia: 'Yevrosiyo' }, ru: { uz: 'Узбекистан', world: 'Весь мир', europe: 'Европа', asia: 'Азия', eurasia: 'Евразия' } };
const GRP = { uz: { north: 'Shimol (Qoraqalpog‘iston, Xorazm)', centre: 'Markaz', south: 'Janub', east: 'Farg‘ona vodiysi', tash: 'Toshkent va atrofi' },
  ru: { north: 'Север (Каракалпакстан, Хорезм)', centre: 'Центр', south: 'Юг', east: 'Ферганская долина', tash: 'Ташкент и окрестности' } };
const GORDER = ['tash', 'east', 'centre', 'south', 'north'];
const LOCV = { uz: { north: 'shimolda', centre: 'markaziy hududlarda', south: 'janubda', east: 'Farg‘ona vodiysida', tash: 'Toshkentda' }, ru: { north: 'на севере', centre: 'в центре', south: 'на юге', east: 'в Ферганской долине', tash: 'в Ташкенте' } };
export function filmSlot(now = Date.now(), plan = FILM_PLAN) {
  const t = new Date(now + 5 * 3600e3), m = t.getUTCHours() * 60 + t.getUTCMinutes(), sun = t.getUTCDay() === 0;
  return plan.filter(p => (p.sun === undefined || p.sun === sun) && m >= p.h * 60 + p.m && m < p.h * 60 + p.m + 18);
}
const sg = v => (v > 0 ? '+' : v < 0 ? '−' : '') + String(Math.abs(Math.round(v)));
const dec = v => String(Math.round(v * 10) / 10).replace('.', ',');
const dlab = (d, L) => { const x = new Date(d + 'T00:00:00Z'); return L === 'uz' ? `${x.getUTCDate()}-${DATE.uz[x.getUTCMonth()]}` : `${x.getUTCDate()} ${DATE.ru[x.getUTCMonth()]}`; };
function spanOf(S, L) {
  const a = new Date(Date.parse(S.first) + 5 * 3600e3), b = new Date(Date.parse(S.last) + 5 * 3600e3), same = a.getUTCMonth() === b.getUTCMonth();
  return L === 'uz' ? (same ? `${a.getUTCDate()}–${b.getUTCDate()}-${DATE.uz[b.getUTCMonth()]}` : `${a.getUTCDate()}-${DATE.uz[a.getUTCMonth()]} – ${b.getUTCDate()}-${DATE.uz[b.getUTCMonth()]}`) + `, ${b.getUTCFullYear()}-yil`
    : (same ? `${a.getUTCDate()}–${b.getUTCDate()} ${DATE.ru[b.getUTCMonth()]}` : `${a.getUTCDate()} ${DATE.ru[a.getUTCMonth()]} – ${b.getUTCDate()} ${DATE.ru[b.getUTCMonth()]}`) + ` ${b.getUTCFullYear()} г.`;
}
// the text of one language, from the film's own facts; lines that the facts do not support are left out
function capLang(L, terr, layer, per, S, M, full = true) {
  const r = new Date(Date.parse(M.run)), hh = String(r.getUTCHours()).padStart(2, '0'), res = M.res === '0p25' ? '0,25°' : '0,1°';
  const head = L === 'uz' ? `${FILM_ICON[layer]} <b>${TERR_N.uz[terr]} — ${PER_UZ[per]} ${FILM_NAME.uz[layer]} prognozi</b>` : `${FILM_ICON[layer]} <b>${TERR_N.ru[terr]} — прогноз ${FILM_NAME.ru[layer]} ${PER_RU[per]}</b>`;
  void hh; const src = L === 'uz' ? `🌐 Manba: ECMWF IFS ${res}` : `🌐 Источник: ECMWF IFS ${res}`;
  const out = [head, `📅 ${spanOf(S, L)}`]; let main = '', rows = [], note = '';
  const G = S.groups || {}, gs = GORDER.filter(g => G[g]);
  if (terr === 'uz' && gs.length) {
    if (layer === 'temp') {
      const lo = gs.reduce((a, g) => (G[g].min < G[a].min ? g : a), gs[0]), hi = gs.reduce((a, g) => (G[g].max > G[a].max ? g : a), gs[0]);
      main = L === 'uz' ? `Eng sovuq ${LOCV.uz[lo]}: <b>${sg(G[lo].min)}°C</b> gacha; eng iliq ${LOCV.uz[hi]}: <b>${sg(G[hi].max)}°C</b> gacha.`
        : `Холоднее всего ${LOCV.ru[lo]}: до <b>${sg(G[lo].min)}°C</b>; теплее всего ${LOCV.ru[hi]}: до <b>${sg(G[hi].max)}°C</b>.`;
      rows = gs.map(g => `▪️ ${GRP[L][g]}: <b>${sg(G[g].min)}…${sg(G[g].max)}°C</b>`);
      if (S.frost_first) { const d = new Date(Date.parse(S.frost_first) + 5 * 3600e3); note = L === 'uz' ? `❄️ Toshkentda −5°C dan past sovuq: ${dlab(d.toISOString().slice(0, 10), 'uz')} dan.` : `❄️ В Ташкенте мороз ниже −5°C: с ${dlab(d.toISOString().slice(0, 10), 'ru')}.`; }
      else if (S.change && Math.abs(S.change.dmax) >= 3) note = L === 'uz' ? `📈 ${dlab(S.change.day, 'uz')} Toshkentda kunduzgi harorat <b>${Math.abs(Math.round(S.change.dmax))}°</b> ga ${S.change.dmax > 0 ? 'ko‘tariladi' : 'pasayadi'}.`
        : `📈 ${dlab(S.change.day, 'ru')} дневная температура в Ташкенте ${S.change.dmax > 0 ? 'повысится' : 'понизится'} на <b>${Math.abs(Math.round(S.change.dmax))}°</b>.`;
    } else if (layer === 'precip') {
      const wet = gs.reduce((a, g) => (G[g].sum > G[a].sum ? g : a), gs[0]), snow = (S.snow_share || 0) >= 0.5;
      main = G[wet].sum < 0.5 ? (L === 'uz' ? 'Sezilarli yog‘in kutilmaydi.' : 'Существенных осадков не ожидается.')
        : (L === 'uz' ? `Eng ko‘p yog‘in ${LOCV.uz[wet]}: <b>${dec(G[wet].sum)} mm</b> gacha${snow ? ', asosan qor' : ''}.` : `Больше всего осадков ${LOCV.ru[wet]}: до <b>${dec(G[wet].sum)} мм</b>${snow ? ', преимущественно снег' : ''}.`);
      rows = gs.map(g => `▪️ ${GRP[L][g]}: <b>${dec(G[g].sum)} ${L === 'uz' ? 'mm' : 'мм'}</b>`);
      if (S.wettest && S.wettest[1] >= 0.5) note = L === 'uz' ? `☔ Toshkentda eng ko‘p yog‘in: ${dlab(S.wettest[0], 'uz')} (<b>${dec(S.wettest[1])} mm</b>).` : `☔ Больше всего осадков в Ташкенте: ${dlab(S.wettest[0], 'ru')} (<b>${dec(S.wettest[1])} мм</b>).`;
    } else if (layer === 'cloud') {
      const cl = gs.reduce((a, g) => (G[g].mean > G[a].mean ? g : a), gs[0]), op = gs.reduce((a, g) => (G[g].mean < G[a].mean ? g : a), gs[0]);
      main = L === 'uz' ? `Eng bulutli ${LOCV.uz[cl]} (o‘rtacha <b>${G[cl].mean}%</b>), eng ochiq ${LOCV.uz[op]} (<b>${G[op].mean}%</b>).` : `Облачнее всего ${LOCV.ru[cl]} (в среднем <b>${G[cl].mean}%</b>), яснее всего ${LOCV.ru[op]} (<b>${G[op].mean}%</b>).`;
      rows = gs.map(g => `▪️ ${GRP[L][g]}: <b>${G[g].mean}%</b>`);
      const D = S.days || {}, ds = Object.keys(D); if (ds.length > 1) { const c = ds.reduce((a, d) => (D[d] < D[a] ? d : a), ds[0]); note = L === 'uz' ? `☀️ Toshkentda eng ochiq kun: ${dlab(c, 'uz')} (<b>${D[c]}%</b>).` : `☀️ Самый ясный день в Ташкенте: ${dlab(c, 'ru')} (<b>${D[c]}%</b>).`; }
    }
  } else if (S.cities) {
    const C = S.cities, nm = k => ((S.names || {})[k] || [k, k])[L === 'uz' ? 0 : 1];
    if (layer === 'temp' && C.hot) main = L === 'uz' ? `Eng issiq: ${nm(C.hot[0])} — <b>${sg(C.hot[1])}°C</b>; eng sovuq: ${nm(C.cold[0])} — <b>${sg(C.cold[1])}°C</b>.` : `Жарче всего: ${nm(C.hot[0])} — <b>${sg(C.hot[1])}°C</b>; холоднее всего: ${nm(C.cold[0])} — <b>${sg(C.cold[1])}°C</b>.`;
    if (layer === 'precip' && C.wet) { main = L === 'uz' ? 'Haftalik yog‘in eng ko‘p bo‘ladigan shaharlar:' : 'Больше всего осадков за неделю:'; rows = C.wet.map(([k, v]) => `▪️ ${nm(k)}: <b>${dec(v)} ${L === 'uz' ? 'mm' : 'мм'}</b>`); }
    if (layer === 'cloud' && C.clear) main = L === 'uz' ? `Eng ochiq: ${nm(C.clear)}; eng bulutli: ${nm(C.dull)}.` : `Яснее всего: ${nm(C.clear)}; облачнее всего: ${nm(C.dull)}.`;
  }
  if (main) out.push(`<blockquote>${main}</blockquote>`);
  if (full && rows.length) out.push((L === 'uz' ? (terr === 'uz' ? '<b>Hududlar bo‘yicha:</b>' : '') : (terr === 'uz' ? '<b>По территориям:</b>' : '')) || null, ...rows);
  if (full && note) out.push(note);
  out.push(src); return out.filter(x => x !== null && x !== '').join('\n');
}
export function postCaption(terr, layer, per, M) {
  const S = ((M.films || []).find(x => x.kind === layer && x.per === per) || {}).sum || { first: M.run, last: M.run };
  for (const [fu, fr] of [[true, true], [true, false], [false, false]]) {   // within Telegram's 1024: the Russian details go first, then the Uzbek
    const c = [capLang('uz', terr, layer, per, S, M, fu), capLang('ru', terr, layer, per, S, M, fr), FOOT].join('\n\n');
    if (tgLen(c) <= 1024) return c;
  }
  return [capLang('uz', terr, layer, per, S, M, false), FOOT].join('\n\n');
}
export const filmPostCaption = (layer, M) => postCaption('uz', layer, '72h', M);
const SUBCAT = { temp: 'temp', precip: 'precip', cloud: 'precip', fog: 'fog', wind: 'wind' };
export function postButtons(P) {
  const deep = x => `https://t.me/${BOT_USER}?start=${x}`;
  if (P.terr === 'uz' && P.per === '72h') return [[u('📅 7 kunlik prognoz', deep(`f_uz_${P.layer}_7d`)), u('📅 14 kunlik prognoz', deep(`f_uz_${P.layer}_14d`))], [u('🔔 Bildirishnomalarni olish', deep(`sub_${SUBCAT[P.layer]}`))]];
  return [[u('🔔 Bildirishnomalarni olish', deep(`sub_${SUBCAT[P.layer]}`)), u('🤖 Bot', deep(`f_${P.terr}_${P.layer}_${P.per}`))]];
}
export const MAX_RUN_AGE = 60;   // h: the last correct set is used while its run is at most 60 h old (00/12 runs reach 360 h; the films restart at the current hour)
// the post's text: the one written at the build from the film's own data (tools/radar/texts.py) when it passed its checks, else the bot's own;
// a run older than 24 h is said plainly (never presented as new)
// the run's date and hour are not shown under posts — they stay in the admin panel (the owner, 25.12.2026); a caption built before that is cleaned
export const noRun = c => String(c || '').replace(/ · (hisob|прогон) \d{1,2}[- ][^\s<·]+ \d{2} UTC/g, '');
export function filmText(P, M, film, now = Date.now()) {
  let c = noRun(film && film.caption && !(film.text_problems || []).length ? film.caption : postCaption(P.terr, P.layer, P.per, M));
  if (now - Date.parse(M.run) > 24 * 3600e3) {
    const r = new Date(Date.parse(M.run)), n = `\n\n<i>⏳ Yangi ECMWF hisobi kechikmoqda: ${r.getUTCDate()}-${DATE.uz[r.getUTCMonth()]} ${String(r.getUTCHours()).padStart(2, '0')} UTC hisobi ishlatildi · Новый прогон ECMWF задерживается: использован прогон ${r.getUTCDate()} ${DATE.ru[r.getUTCMonth()]} ${String(r.getUTCHours()).padStart(2, '0')} UTC</i>`;
    if (tgLen(c + n) <= 1024) c += n;
  }
  return c;
}
export const techNote = P => `⏳ <b>${TERR_N.uz[P.terr]} — ${PER_UZ[P.per]} ${FILM_NAME.uz[P.layer]} prognozi</b>\nTexnik kechikish: ECMWF modelining yangi ma’lumotlari hali tayyor emas. Prognoz tayyor bo‘lishi bilan botda paydo bo‘ladi.\n\n` +
  `⏳ <b>${TERR_N.ru[P.terr]} — прогноз ${FILM_NAME.ru[P.layer]} ${PER_RU[P.per]}</b>\nТехническая задержка: новые данные модели ECMWF ещё не готовы. Прогноз появится в боте, как только будет готов.\n\n${FOOT}`;
const metaOf = terr => getJson(terr === 'uz' ? FILES.filmMeta() : FILES.wmeta(terr));
const fileOf = (terr, layer, per, L = 'uz') => terr === 'uz' ? FILES.film(layer, per) : FILES.wfilm(terr, layer, L);
// the run a post at time t should carry: the newest 00/12 UTC run complete about 10 h after its start (00 UTC → ~10:00 UTC)
export function expectedRun(t) { const d = new Date(t - 10 * 3600e3); d.setUTCMinutes(0, 0, 0); d.setUTCHours(d.getUTCHours() - d.getUTCHours() % 12); return d.toISOString().slice(0, 16) + 'Z'; }
export const FILM_WAIT_H = 4;   // a late build: the post waits for the fresh, checked set up to 4 h after its time (not past 22:00), then the last correct set
// today's posts whose time has come (until 22:00 Tashkent), in the plan's order (the owner, 25.12.2026: a late build is posted the same day, in order, once)
export function filmQueue(now = Date.now(), plan = FILM_PLAN) {
  const t = new Date(now + 5 * 3600e3), m = t.getUTCHours() * 60 + t.getUTCMinutes(), sun = t.getUTCDay() === 0;
  return plan.filter(p => (p.sun === undefined || p.sun === sun) && m >= p.h * 60 + p.m && m < 22 * 60);
}
const slotAt = (now, P) => Date.parse(`${tday(now)}T${String(P.h).padStart(2, '0')}:${String(P.m).padStart(2, '0')}:00Z`) - 5 * 3600e3;
export async function postFilms(env, now = Date.now(), plan = FILM_PLAN) {
  const due = filmQueue(now, plan); if (!due.length) return 'outside window';
  if ((await kv(env, 'post_off_films')) === '1') return 'paused';
  const day = tday(now), res = [];
  for (const P of due) {   // in the plan's order; at most ONE post per run of the cron (a late series goes out 10 minutes apart, in order)
    const pk = `film_post_${day}_${P.id}`; if (await kv(env, pk)) { res.push(P.id + ': already'); continue; }
    if (P.terr === 'uz' && P.per === '72h' && (await kv(env, `film_post_${day}_${P.layer}`))) { res.push(P.id + ': already (old version)'); continue; }   // posted today by the version before 25.12.2026 (ids cloud/temp/precip)
    if (res.some(r => /: posted$/.test(r))) break;
    if (P.terr !== 'uz') {   // world / Europe / Asia: paused until the owner resumes them in the admin panel
      const wo = await kv(env, 'post_off_world'); if (wo === null || wo === undefined || wo === '') await kv(env, 'post_off_world', '1');
      if (wo !== '0') { res.push(P.id + ': world paused'); continue; }
    }
    const M = await metaOf(P.terr), age = M && M.run ? (now - Date.parse(M.run)) / 3600e3 : Infinity;
    const film = M && (M.films || []).find(x => x.kind === P.layer && x.per === P.per);
    const t0 = slotAt(now, P), want = expectedRun(t0), texted = film && ((film.caption && !(film.text_problems || []).length) || film.sum), fresh = M && M.run && M.run >= want && texted;
    if (!fresh && now < Math.min(t0 + FILM_WAIT_H * 3600e3, Date.parse(`${day}T22:00:00Z`) - 5 * 3600e3 - 1)) {   // the build is late: wait, keep the order
      await late(env, `film_wait_${day}_${P.id}`, `⏳ <b>Видео ${esc(P.id)}</b> (${P.h}:${String(P.m).padStart(2, '0')}): свежий прогон ECMWF ${esc(want)} ещё не собран и не проверен (в боте ${esc(M && M.run || '—')}). Пост выйдет сразу после успешной проверки, в том же порядке; если к ${new Date(Math.min(t0 + FILM_WAIT_H * 3600e3, Date.parse(day + 'T17:00:00Z')) + 5 * 3600e3).toISOString().slice(11, 16)} его не будет — по последнему корректному набору с честной датой.`);
      res.push(P.id + ': waiting for ' + want); break;
    }
    if (!M || !M.run || age > MAX_RUN_AGE || !film || !texted) {   // nothing usable: a short technical note instead of silence, and the owner is told
      await kv(env, pk, 'technical note');
      const tr = await tg(env, 'sendMessage', { chat_id: CHAN, parse_mode: 'HTML', text: techNote(P) });
      await late(env, `film_late_${day}_${P.id}`, `⚠️ <b>Видео ${esc(P.id)}</b> (${P.h}:${String(P.m).padStart(2, '0')}): ${!M || !M.run ? 'набора роликов нет' : !film ? 'этого ролика нет в наборе' : !texted ? 'у ролика нет проверенного текста' : `прогон ECMWF ${esc(M.run)} старше ${MAX_RUN_AGE} ч`} — в канал ушло сообщение о технической задержке${tr.ok ? '' : ' (не отправилось: ' + esc(tr.description || '') + ')'}.`);
      res.push(P.id + ': technical note'); break;
    }
    await kv(env, pk, 'sending');
    const url = fileOf(P.terr, P.layer, P.per), v = `${M.run}_${M.made}`;
    const r = await tg(env, 'sendVideo', { chat_id: CHAN, video: `${url}?v=${encodeURIComponent(v)}`, caption: filmText(P, M, film, now), parse_mode: 'HTML', supports_streaming: true, reply_markup: { inline_keyboard: postButtons(P) } });
    if (!r.ok) { await kv(env, pk, ''); console.log('film channel', r.description); res.push(P.id + ': error ' + r.description); continue; }
    await kv(env, pk, new Date(now).toISOString()); await kv(env, `msg_film_${day}_${P.id}`, JSON.stringify(msgIds(r)));
    await kv(env, `film_meta_${day}_${P.id}`, JSON.stringify({ run: M.run, made: M.made, text: !!(film.caption && !(film.text_problems || []).length) }));
    if (r.result && r.result.video && r.result.video.file_id) await kv(env, `fid:${url}:${v}`, r.result.video.file_id);   // the bot reuses the channel's copy
    const admin = await kv(env, 'admin');
    if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `${FILM_ICON[P.layer]} <b>${esc(P.id)}</b> · ${esc(day)} ${P.h}:${String(P.m).padStart(2, '0')} — в канале ✓ (прогон ${esc(M.run)})` });
    res.push(P.id + ': posted');
  }
  return res.some(r => /: posted$/.test(r)) ? 'posted' : res.join('; ');
}
// Today's channel films brought up to date IN PLACE (the owner, 25.12.2026: «придётся обновить видео в канале и его текст под постом»):
// a post sent without the build's full text (or every post of today, after the admin's «🔁 Обновить сегодняшние видео в канале»)
// gets the newer checked film and its text by editMessageMedia — the same post, the same buttons, nothing deleted; once per post, one per run.
export async function refreshFilms(env, now = Date.now(), plan = FILM_PLAN) {
  const day = tday(now), forced = (await kv(env, `film_refresh_${day}`)) === '1', out = [];
  for (const P of plan) {
    for (const key of P.terr === 'uz' && P.per === '72h' ? [P.id, P.layer] : [P.id]) {   // P.layer: the same post made by the version before 25.12.2026
    const posted = await kv(env, `film_post_${day}_${key}`), ids = JSON.parse((await kv(env, `msg_film_${day}_${key}`)) || '[]');
    if (!posted || !/^\d{4}-/.test(posted) || !ids.length || (await kv(env, `film_edit_${day}_${key}`))) continue;
    const info = JSON.parse((await kv(env, `film_meta_${day}_${key}`)) || 'null'), M = await metaOf(P.terr);
    const film = M && (M.films || []).find(x => x.kind === P.layer && x.per === P.per);
    if (!film || !film.caption || (film.text_problems || []).length) continue;   // only a checked set with its own text
    if (!((!info || !info.text) || (forced && (!info || info.made !== M.made)))) continue;
    const url = fileOf(P.terr, P.layer, P.per), v = `${M.run}_${M.made}`;
    const r = await tg(env, 'editMessageMedia', { chat_id: CHAN, message_id: ids[0], reply_markup: { inline_keyboard: postButtons(P) },
      media: { type: 'video', media: `${url}?v=${encodeURIComponent(v)}`, caption: filmText(P, M, film, now), parse_mode: 'HTML', supports_streaming: true } });
    if (!r.ok) { out.push(P.id + ': ' + (r.description || 'error')); if (!/not modified/i.test(r.description || '')) continue; }
    await kv(env, `film_edit_${day}_${key}`, new Date(now).toISOString()); await kv(env, `film_meta_${day}_${key}`, JSON.stringify({ run: M.run, made: M.made, text: true }));
    const admin = await kv(env, 'admin');
    if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🔁 <b>${esc(P.id)}</b>${key !== P.id ? ' (пост прежней версии)' : ''} — пост в канале обновлён: новый ролик и текст (прогон ${esc(M.run)})` });
    out.push(P.id + ': updated'); return out.join('; ');
    }
  }
  return out.join('; ') || 'nothing';
}
const ECMWF_BASES = ['https://data.ecmwf.int/forecasts', 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com', 'https://storage.googleapis.com/ecmwf-open-data'];
const ecIndex = (base, run, res, step) => `${base}/${run.toISOString().slice(0, 10).replace(/-/g, '')}/${String(run.getUTCHours()).padStart(2, '0')}z/ifs/${res}/oper/${run.toISOString().slice(0, 13).replace(/[-T]/g, '')}0000-${step}h-oper-fc${res === '0p1' ? '-sfc' : ''}.index`;
async function ecAvail(run, res, step) {   // {ok, base} — the main server first; a network error is not «no run»: the mirrors are asked
  let err = '';
  for (const base of ECMWF_BASES) {
    const r = await fetch(ecIndex(base, run, res, step), { method: 'HEAD' }).catch(e => ({ ok: false, status: 0, err: String(e) }));
    if (r.ok) return { ok: true, base };
    if (r.status === 404 && base === ECMWF_BASES[0]) return { ok: false, base, err: '' };
    err = `${base.split('/')[2]}: ${r.status || r.err}`;
  }
  return { ok: false, err };
}
export async function ecmwfWatch(env, now = Date.now()) {
  const t = new Date(now); t.setUTCMinutes(0, 0, 0); t.setUTCHours(t.getUTCHours() - t.getUTCHours() % 12);
  const S = JSON.parse((await kv(env, 'ecmwf_seen')) || '{}'); S.checked = new Date(now).toISOString(); S.err = ''; const out = [];
  for (const [set, res, step, wf, meta] of [['uz', '0p1', 360, 'radar.yml', FILES.filmMeta()], ['world', '0p25', 192, 'world.yml', FILES.wmeta('world')]]) {
    for (let k = 0; k < 2; k++) {
      const run = new Date(t.getTime() - k * 12 * 3600e3), A = await ecAvail(run, res, step);
      if (A.err) S.err = A.err;
      if (!A.ok) continue;
      const iso = run.toISOString().slice(0, 16) + 'Z'; S[set] = iso; S[set + '_src'] = A.base;
      const M = await getJson(meta);
      if ((!M || !M.run || M.run < iso) && !(await kv(env, `ec_disp_${set}_${iso}`))) {
        const ok = await ghDispatch(env, wf, { force: 'no' }); await kv(env, `ec_disp_${set}_${iso}`, ok ? new Date(now).toISOString() : '');
        S[set + '_disp'] = ok ? new Date(now).toISOString() : 'failed'; out.push(`${set} ${iso} → ${wf} ${ok ? '✓' : '✗'}`);
      }
      break;
    }
  }
  await kv(env, 'ecmwf_seen', JSON.stringify(S)); return out.join('; ') || 'nothing new';
}
// a delayed ECMWF run: the films are older than 30 h — the owner is told once a day per territory
export async function runWatch(env, now = Date.now()) {
  const out = [];
  for (const terr of ['uz', 'world']) {
    const M = await metaOf(terr); if (!M || !M.run) continue;
    if (terr === 'world' && (await kv(env, 'post_off_world')) !== '0') continue;
    const age = (now - Date.parse(M.run)) / 3600e3;
    if (age > 30) { const S = JSON.parse((await kv(env, 'ecmwf_seen')) || '{}'); await late(env, `run_late_${tday(now)}_${terr}`, `⏳ <b>Задержка прогона ECMWF</b> (${terr === 'uz' ? 'Узбекистан' : 'мир/Европа/Азия'}): ролики по прогону ${esc(M.run)} (${Math.round(age)} ч назад).\nПоследний замеченный на сервере прогон: ${esc(S[terr === 'uz' ? 'uz' : 'world'] || '—')} · проверка ${S.checked ? tash(S.checked) : '—'}${S.err ? ' · ошибка: ' + esc(S.err) : ''}.\nПубликации идут по последнему корректному набору до ${MAX_RUN_AGE} ч, затем — сообщение о технической задержке.`); out.push(terr + ' late'); }
  }
  return out.join(', ') || 'ok';
}

// Every production build on GitHub Actions (the owner, 25.12.2026): its last run, its try (a failed build retries itself after 10, 20, 30 min),
// and a FINAL failure — the 4th try failed, or a retry never came — is told to the admin once, with the reason (the failed step), the time,
// the link and the last successful update. The admin panel reads the same record (kv build_status).
export const BUILDS = [['radar.yml', 'Видео Узбекистана', [[8, 50], [10, 50], [12, 50], [20, 50], [22, 50], [0, 50]]], ['world.yml', 'Видео мира · Европы · Азии', [[9, 15], [12, 15], [21, 15], [0, 15]]],
  ['fog.yml', 'Туман', [[1, 50], [13, 50]]], ['tempmap.yml', 'Карта фактической температуры', [[3, 20], [9, 20], [15, 20]]], ['mountains.yml', 'Горы (метеограммы)', [[3, 25]]],
  ['districts.yml', 'Районы', [[10, 20], [22, 20]]], ['weekly.yml', 'Недельные карты', [[4, 0]]], ['short.yml', 'Погода сегодня', [[0, 40], [11, 40]]], ['backup.yml', 'Резервная копия базы', [[23, 0]]]];
export const attemptOf = R => { const m = /attempt (\d+)/.exec((R && (R.display_title || R.name)) || ''); return m ? +m[1] : 1; };
export function nextBuild(times, now = Date.now()) {   // the next start (UTC hour, minute) → its time
  let best = Infinity; for (const [h, m] of times) { const d = new Date(now); d.setUTCHours(h, m, 0, 0); if (d.getTime() <= now) d.setUTCDate(d.getUTCDate() + 1); best = Math.min(best, d.getTime()); }
  return new Date(best).toISOString();
}
export async function buildWatch(env, now = Date.now()) {
  if (!(env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN)) return 'no token';
  const S = JSON.parse((await kv(env, 'build_status')) || '{}'), out = [];
  for (const [wf, name] of BUILDS) {
    const r = await gh(env, `actions/workflows/${wf}/runs?per_page=10`); if (!r.ok) { out.push(wf + ' ?'); continue; }
    const runs = (await r.json()).workflow_runs || [], R = runs[0]; if (!R) continue;
    const ok = runs.find(x => x.conclusion === 'success'), A = attemptOf(R);
    const rec = { id: R.id, status: R.status, conclusion: R.conclusion, attempt: A, url: R.html_url, at: R.created_at, upd: R.updated_at, last_ok: ok ? ok.updated_at : (S[wf] || {}).last_ok || null };
    const final = R.status === 'completed' && ['failure', 'timed_out', 'startup_failure'].includes(R.conclusion) && (A >= 4 || now - Date.parse(R.updated_at) > (A * 10 + 20) * 60e3);
    if (final && !(await kv(env, `build_fail_${R.id}`))) {
      let why = R.conclusion; const j = await gh(env, `actions/runs/${R.id}/jobs`);
      if (j.ok) { const J = (await j.json()).jobs || []; const fj = J.find(x => x.conclusion === 'failure') || J[0]; const st = fj && (fj.steps || []).find(x => x.conclusion === 'failure'); if (fj) why = `задание «${fj.name}»${st ? `, шаг «${st.name}»` : ''}`; }
      rec.why = why; await late(env, `build_fail_${R.id}`, `❌ <b>Сборка «${esc(name)}» не удалась</b>${A >= 4 ? ' после 4 попыток (повторы через 10, 20, 30 мин)' : ''}.\nПричина: ${esc(why)}\nВремя: ${tash(R.updated_at)}\nПоследнее успешное обновление: ${rec.last_ok ? tash(rec.last_ok) : '—'}\nОпубликованные материалы не заменены — работает последний проверенный набор.\n<a href="${R.html_url}">Открыть в GitHub Actions</a>`);
      out.push(wf + ' FINAL FAILURE');
    }
    S[wf] = rec;
  }
  S.checked = new Date(now).toISOString(); await kv(env, 'build_status', JSON.stringify(S)); return out.join(', ') || 'ok';
}

// «Данные обновились» (the owner, 25.12.2026): when any photo or video set is replaced by a new checked one, the admin gets ONE message:
// what was updated (run, time), and whether ALL photos and videos are now on fresh data (each against its own update rhythm).
export const MATS = [['🎬 Видео Узбекистана', () => FILES.filmMeta(), 24], ['🌍 Видео мира, Европы, Азии', () => FILES.wmeta('world'), 24],
  ['🌡 Карта фактической температуры', () => FILES.factMeta(), 7], ['🌤 Погода сегодня', () => FILES.shortMeta(), 13], ['🌫 Туман', () => FILES.fogMeta(), 13],
  ['⛰️ Горы', () => FILES.mtnMeta(), 25], ['📅 Недельные карты', () => FILES.weekMeta(), 8 * 24]];
export async function freshWatch(env, now = Date.now()) {
  if ((await kv(env, 'notify_fresh')) === '0') return 'off';
  const old = JSON.parse((await kv(env, 'fresh_seen')) || 'null'), seen = {}, rows = [], upd = [];
  for (const [name, url, maxH] of MATS) {
    const M = await getJson(url()); if (!M || !M.made) { rows.push(`• ${name}: нет данных`); continue; }
    seen[name] = M.made; const age = (now - Date.parse(M.made)) / 3600e3, ok = age <= maxH;
    const run = M.run ? ` · прогон ECMWF ${esc(utc(String(M.run).replace(/T(\d\d)Z$/, 'T$1:00Z')))}` : '';
    rows.push(`${ok ? '✓' : '⚠️'} ${name}: ${tash(M.made)}${run}${ok ? '' : ` — старше ${maxH} ч`}`);
    if (old && old[name] !== M.made) upd.push(`🔄 <b>${name}</b> — новый проверенный набор${run}${M.films ? ` · роликов: ${M.films.length}` : ''}`);
  }
  await kv(env, 'fresh_seen', JSON.stringify(seen));
  if (!old || !upd.length) return old ? 'no change' : 'first look';   // the first look only remembers
  const allFresh = !rows.some(r => !r.startsWith('✓')), admin = await kv(env, 'admin'); if (!admin) return 'no admin';
  await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', disable_web_page_preview: true, text: `✅ <b>Данные обновились</b>\n${upd.join('\n')}\n\n<b>Все материалы:</b>\n${rows.join('\n')}\n\n${allFresh ? '🟢 На всех фото и видео сформированы свежие данные.' : '🟡 Не все материалы свежие — отмечены ⚠️.'}` });
  return 'told: ' + upd.length;
}

export async function postTemp(env, now = Date.now()) {
  const slot = tempSlot(now); if (!slot) return 'outside window';
  if ((await kv(env, 'post_off_temp')) === '1') return 'paused';
  const day = tday(now), pk = `temp_post_${day}_${slot}`; if (await kv(env, pk)) return 'already';
  const M = await getJson(FILES.factMeta()), want = new Date(Date.parse(`${day}T${String(slot).padStart(2, '0')}:00:00Z`) - 5 * 3600e3).toISOString().slice(0, 16) + 'Z';
  if (!M || M.valid !== want || !M.obs) {
    const t = new Date(now + 5 * 3600e3); if (t.getUTCMinutes() >= 30 && t.getUTCHours() === slot + 1) await late(env, 'temp_late_' + day + slot, `⚠️ <b>Карта температуры</b> (${slot}:00): карта этого срока не готова — пост не опубликован.`);
    return 'not ready';
  }
  const cap = tempCaption(M);
  await kv(env, pk, 'sending'); const v = Math.floor(Date.parse(M.made) / 1000);
  // one photo, the Uzbek map (the owner, 24.12.2026), the caption with all centres in both languages
  const r = await tg(env, 'sendPhoto', { chat_id: CHAN, photo: `${FILES.factNow('uz')}?v=${v}`, caption: cap, parse_mode: 'HTML' });
  if (!r.ok) { await kv(env, pk, ''); console.log('temp channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date(now).toISOString()); await kv(env, `msg_temp_${day}_${slot}`, JSON.stringify(msgIds(r)));
  const admin = await kv(env, 'admin');
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🌡 <b>Карта температуры</b> · ${esc(day)} ${slot}:00 — в канале ✓\n• Цифры: ${Object.keys(M.obs).length} метеостанций · цвет: ECMWF IFS ${M.res === '0p1' ? '0,1°' : '0,25°'}, прогон ${esc(M.run || '')}` });
  return 'posted';
}
// The maps follow the data (the owner, 24.12.2026: «картина должна формироваться на момент обновления данных»). Every 10 minutes the bot
// asks data.ecmwf.int whether the newest IFS run (00/06/12/18 UTC) already has the step of the current 3-hour valid time; a new run or a new
// valid time starts tempmap.yml once. After each SYNOP term (every 3 hours) it starts the observation map.
export async function ghDispatch(env, wf, inputs) {
  const tok = env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN; if (!tok) return false;
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${wf}/dispatches`, { method: 'POST',
    headers: { authorization: `Bearer ${tok}`, accept: 'application/vnd.github+json', 'user-agent': 'osmon-bot', 'content-type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs }) }).catch(() => ({ ok: false }));
  return r.ok;
}
// OSMON LIVE · Joriy ob-havo (the owner, 27.12.2026): every half hour, after the airports' :00 and :30 reports reach the database, the bot
// starts osmon-live.yml once. The run checks the fresh METAR/SYNOP carefully and, only when fog or snow is confirmed and new (a new place,
// stronger snow, worse visibility), builds the 3D film with the Uzbek voice and posts it to the channel itself (#muhimhabar). Nothing
// observed → nothing posted. Pause: /panel or meta key post_off_live = 1.
// the mini app «Osmon · по часам»: the page lives in the repository (telegram/live.html) and is served here as HTML (cached 5 minutes)
let APP = null;
export async function appPage() {
  if (!APP || Date.now() - APP.t > 300e3) {
    const r = await fetch(`${RAW}/main/telegram/live.html?t=${Math.floor(Date.now() / 300e3)}`).catch(() => null);
    if (r && r.ok) APP = { t: Date.now(), html: await r.text() };
  }
  return APP ? new Response(APP.html, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'max-age=300' } }) : new Response('Osmon: try again in a minute', { status: 503 });
}
export function liveSlot(now = Date.now()) {
  const t = new Date(now), m = t.getUTCMinutes();
  const half = m >= 5 && m < 25 ? 'a' : m >= 35 && m < 55 ? 'b' : null;
  return half ? `live_d_${t.toISOString().slice(0, 13)}_${half}` : null;
}
export async function liveWatch(env, now = Date.now()) {
  if ((await kv(env, 'post_off_live')) === '1') return 'paused';
  const k = liveSlot(now); if (!k) return 'outside window';
  if (await kv(env, k)) return 'already';
  if (await ghDispatch(env, 'osmon-live.yml', {})) { await kv(env, k, '1'); return 'started'; }
  return 'dispatch failed';
}
export function tmValid(now = Date.now()) { const t = new Date(now + 90 * 60e3); t.setUTCMinutes(0, 0, 0); t.setUTCHours(t.getUTCHours() - t.getUTCHours() % 3); return t; }
export async function tempWatch(env, now = Date.now()) {
  if ((await kv(env, 'job_off_temp_watch')) === '1') return 'paused';
  const out = [], valid = tmValid(now), base = new Date(now); base.setUTCMinutes(0, 0, 0); base.setUTCHours(base.getUTCHours() - base.getUTCHours() % 6);
  void valid; void base;   // the model-only map is no longer built on its own: the station map takes its model colour itself
  // the station map three times a day (the owner, 24.12.2026): after the 08:00, 14:00 and 20:00 terms (03, 09, 15 UTC), at :20 and again
  // at :50 of the term's hour for late reports
  const t = new Date(now), m = t.getUTCMinutes(), h = t.getUTCHours(), half = m >= 20 && m < 40 ? 'a' : m >= 50 ? 'b' : null, fk = `tm_fact_${t.toISOString().slice(0, 13)}_${half}`;
  if ([3, 9, 15].includes(h) && half && !(await kv(env, fk)) && (await ghDispatch(env, 'tempmap.yml', { force: 'no', mode: 'fact' }))) { await kv(env, fk, '1'); out.push('fact'); }
  return out.join(', ') || 'nothing new';
}
export async function postMountains(env, now = Date.now()) {
  if (!mtnWindow(now)) return 'outside window';
  if ((await kv(env, 'post_off_mtn')) === '1') return 'paused';
  const day = tday(now), pk = 'mtn_post_' + day; if (await kv(env, pk)) return 'already';
  const M = await getJson(FILES.mtnMeta());
  if (!M || M.sample || M.today !== day || !M.caption) {
    if (new Date(now + 5 * 3600e3).getUTCHours() === 10 && new Date(now + 5 * 3600e3).getUTCMinutes() >= 30) await late(env, 'mtn_late_' + day, '⚠️ <b>Погода в горах</b>: сегодняшнее видео не готово — пост не опубликован.');
    return 'not ready';
  }
  await kv(env, pk, 'sending'); const v = Math.floor(Date.parse(M.made) / 1000);
  const r = await sendFilms(env, CHAN, ['uz', 'ru'].map(L => `${FILES.mtn(L)}?v=${v}`), addLink(M.caption, 'mtn'));
  if (!r.ok) { await kv(env, pk, ''); console.log('mountains channel', r.description); return 'error: ' + r.description; }
  await kv(env, pk, new Date(now).toISOString()); await kv(env, 'msg_mtn_' + day, JSON.stringify(msgIds(r)));
  await notifyPost(env, { cat: 'mtn', pk, mid: firstId(r), terr: 'mtn', at: now, text: M.caption_one ? { uz: short(M.caption_one.uz), ru: short(M.caption_one.ru) } : null }).catch(e => logErr(env, 'notify mtn', e));
  const admin = await kv(env, 'admin');
  if (admin) await tg(env, 'sendMessage', { chat_id: admin, parse_mode: 'HTML', text: `🛰 <b>Погода в горах</b> · ${esc(day)}\n• Данные: ECMWF IFS ${M.res === '0p25' ? '0,25° (резерв)' : '0,1°'}, прогон ${utc(M.run)}\n• Видео uz + ru в канале ✓` });
  return 'posted';
}
async function fogReply(env, chat, L) {
  const F = await getJson(FILES.filmMeta());
  if (F && F.run && Date.now() - Date.parse(F.run) < 36 * 3600e3 && (F.films || []).some(x => x.kind === 'fog') && await exists(FILES.film('fog', '48h'))) return sendFilm(env, chat, L, 'uz', 'fog', '48h');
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


/* ---------- the channel post → the subscribers of its category: one short note each, a link to the post, never the media again ---------- */
export const subLink = cat => `\n<a href="https://t.me/${BOT_USER}?start=sub_${cat}">🔔 Получать такие прогнозы · Bunday prognozlarni olish</a>`;
export function addLink(caption, cat, limit = CAP) { const c = caption + subLink(cat); return tgLen(c) <= limit ? c : caption; }
const msgIds = r => (r && r.result ? (Array.isArray(r.result) ? r.result : [r.result]).map(x => x.message_id).filter(Boolean) : []);
const firstId = r => r && r.result ? (Array.isArray(r.result) ? r.result[0] && r.result[0].message_id : r.result.message_id) : null;
const plain = h => String(h || '').replace(/<blockquote expandable>[\s\S]*?<\/blockquote>/g, '').replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
export function short(h, n = 220) {   // the first sentences of a comment, at most n characters, never cut inside a word
  const t = plain(h).replace(/[ \t]+/g, ' ').split('\n').map(s => s.trim()).filter(s => s && !/^(📣|🤖|ℹ️|🔔)/.test(s)).slice(1).join(' ');
  if (t.length <= n) return t; const c = t.slice(0, n); const i = Math.max(c.lastIndexOf('. '), c.lastIndexOf('! '));
  return i > 60 ? c.slice(0, i + 1) : c.slice(0, c.lastIndexOf(' ')) + '…';
}
const DATE = { ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
  uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'] };
const when = (t, L) => { const d = new Date(t + TZ * 3600e3), z = n => String(n).padStart(2, '0');
  return L === 'ru' ? `${d.getUTCDate()} ${DATE.ru[d.getUTCMonth()]}, ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}` : `${d.getUTCDate()}-${DATE.uz[d.getUTCMonth()]}, ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}`; };
export function noteFor(L, cat, terr, at, text, mid) {
  const N = NT[L], kb = [[...(mid ? [u(N.see, `https://t.me/${CHAN_USER}/${mid}`)] : [])], [b(N.setup, `N:${L}`)]].filter(r => r.length);
  return { text: `${N.newPost} ${CI[cat]} ${CL[L][cat]}</b>\n📍 ${terrName(terr, L)} · ${when(at, L)}${text ? '\n' + esc(text) : ''}`, kb };
}
const matchTerr = (P, terr) => !P.terr.length || P.terr.includes(terr) || (terr === 'uz' && P.terr.some(t => t === 'mtn' || /^r\d+$/.test(t))) || (terr === 'mtn' && P.terr.includes('uz'));
export async function notifyPost(env, o) {   // o: {cat, pk, mid, terr, text: {uz, ru}, at}
  const rows = await qa(env, `SELECT p.chat_id, p.cats, p.terr, COALESCE(l.lang, s.lang) AS lang FROM prefs p JOIN users s ON s.chat_id = p.chat_id
    LEFT JOIN osmon_lang l ON l.chat_id = p.chat_id WHERE s.sub_ok = 1 AND COALESCE(s.blocked, 0) = 0 AND (',' || p.cats || ',') LIKE ?1`, `%,${o.cat},%`) || [];
  let n = 0;
  for (const r of rows) {
    const P = prefsOf(r); if (!matchTerr(P, o.terr || 'uz')) continue;
    const L = LANGS.includes(r.lang) ? r.lang : 'ru', m = noteFor(L, o.cat, o.terr || 'uz', o.at || Date.now(), o.text && o.text[L], o.mid);
    const body = { method: 'sendMessage', params: { chat_id: r.chat_id, text: m.text, parse_mode: 'HTML', disable_web_page_preview: true, reply_markup: { inline_keyboard: m.kb } } };
    if (await qr(env, 'INSERT OR IGNORE INTO outq (dedup, chat_id, kind, body, made) VALUES (?1, ?2, ?3, ?4, ?5)', `post:${o.pk}:${r.chat_id}`, r.chat_id, 'post', JSON.stringify(body), iso())) n++;
  }
  await kv(env, `notified_${o.pk}`, String(n)); return n;
}
// the send queue: Telegram's limits (≈25 messages a second, retry_after on 429); a note older than 3 h is dropped (no backlog after a pause);
// a user who left the channel meanwhile gets nothing; one who blocked the bot is marked and skipped from then on
export async function drain(env, budget = 20000, pace = 40) {
  const t0 = Date.now(); let sent = 0;
  const rows = await qa(env, 'SELECT * FROM outq WHERE sent IS NULL AND err IS NULL ORDER BY id LIMIT 400') || [];
  for (const r of rows) {
    if (Date.now() - t0 > budget) break;
    const age = Date.now() - Date.parse(r.made); if (age > (r.kind === 'bc' ? 24 : 3) * 3600e3) { await qr(env, 'UPDATE outq SET err = ?2 WHERE id = ?1', r.id, 'stale'); continue; }
    if (r.kind !== 'bc') { const s = await q1(env, 'SELECT sub_ok FROM users WHERE chat_id = ?1', r.chat_id); if (!s || s.sub_ok !== 1) { await qr(env, 'UPDATE outq SET err = ?2 WHERE id = ?1', r.id, 'paused'); continue; } }
    const B = JSON.parse(r.body); let x = await tg(env, B.method, B.params);
    if (!x.ok && x.error_code === 429) { await new Promise(z => setTimeout(z, ((x.parameters && x.parameters.retry_after) || 2) * 1000)); x = await tg(env, B.method, B.params); }
    if (x.ok) { await qr(env, 'UPDATE outq SET sent = ?2 WHERE id = ?1', r.id, iso()); sent++; }
    else if (x.error_code === 403) { await qr(env, 'UPDATE outq SET err = ?2 WHERE id = ?1', r.id, 'blocked'); await qr(env, 'UPDATE users SET blocked = 1 WHERE chat_id = ?1', r.chat_id); }
    else if (x.error_code !== 429) await qr(env, 'UPDATE outq SET err = ?2 WHERE id = ?1', r.id, String(x.description || x.error_code || 'error').slice(0, 120));
    if (pace) await new Promise(z => setTimeout(z, pace));
  }
  return sent;
}
// the personal daily forecast at the chosen hour (Tashkent): for now the «today» film of Uzbekistan (morning → the day film, evening → the night film)
export async function dailyTick(env, now = Date.now()) {
  const t = new Date(now + TZ * 3600e3), h = t.getUTCHours(), day = tday(now); if (!DAILY_HOURS.includes(h)) return 0;
  const M = await shortMeta(), filmOk = !!(M && M.files && M.made && now - Date.parse(M.made) <= 14 * 3600e3);
  const rows = await qa(env, `SELECT p.chat_id, COALESCE(l.lang, s.lang) AS lang FROM prefs p JOIN users s ON s.chat_id = p.chat_id LEFT JOIN osmon_lang l ON l.chat_id = p.chat_id
    WHERE p.dh = ?1 AND COALESCE(p.dlast, '') <> ?2 AND s.sub_ok = 1 AND COALESCE(s.blocked, 0) = 0`, h, day) || [];
  const v = filmOk ? String(Math.floor(Date.parse(M.made) / 1000)) : '';
  for (const r of rows) {
    const L = LANGS.includes(r.lang) ? r.lang : 'ru', mp = await mainPlace(env, r.chat_id), got = mp ? await dPlace(env, mp) : null;
    if (got && got.p) {   // the personal forecast for the saved main place
      let cap = cardText(got.p, got.meta, L); if (tgLen(cap) > 1024) cap = cap.split('\n').filter(l => !/^<i>(Прогноз для центра|Prognoz markaz)/.test(l) && !/Узгидромет|O‘zgidromet/.test(l)).join('\n');
      if (tgLen(cap) > 1024) cap = cap.slice(0, 1000);
      const url = `${DFC}/img/${mp}_a14_${L}.jpg`, ver = String(Date.parse(got.meta.made) / 1000 | 0), fid2 = await kv(env, `fid:${url}:${ver}`);
      const body = { method: 'sendPhoto', params: { chat_id: r.chat_id, photo: fid2 || `${url}?v=${ver}`, caption: cap, parse_mode: 'HTML', reply_markup: { inline_keyboard: [[b(DT[L].b.toPlace, `Dp:${L}:${mp}`), b(NT[L].setup, `Nd:${L}`)]] } } };
      await qr(env, 'INSERT OR IGNORE INTO outq (dedup, chat_id, kind, body, made) VALUES (?1, ?2, ?3, ?4, ?5)', `daily:${day}:${r.chat_id}`, r.chat_id, 'daily', JSON.stringify(body), iso(now));
      await qr(env, 'UPDATE prefs SET dlast = ?2 WHERE chat_id = ?1', r.chat_id, day); continue;
    }
    if (!filmOk) continue;   // no place and no fresh film: nothing to send (tried again at the next tick of this hour)
    const fid = await kv(env, `fid:${FILES.short(L)}:${v}`);
    const cap = M.comment && M.comment[L] ? capOne(M.comment[L], L) : `<b>${T[L].today}</b>`;
    const body = { method: 'sendVideo', params: { chat_id: r.chat_id, video: fid || `${FILES.short(L)}?v=${v}`, caption: cap, parse_mode: 'HTML', supports_streaming: true, reply_markup: { inline_keyboard: [[b(NT[L].setup, `Nd:${L}`), b(T[L].home, `h:${L}`)]] } } };
    await qr(env, 'INSERT OR IGNORE INTO outq (dedup, chat_id, kind, body, made) VALUES (?1, ?2, ?3, ?4, ?5)', `daily:${day}:${r.chat_id}`, r.chat_id, 'daily', JSON.stringify(body), iso(now));
    await qr(env, 'UPDATE prefs SET dlast = ?2 WHERE chat_id = ?1', r.chat_id, day);
  }
  return rows.length;
}

/* ---------- users: who, when, what (counters only), the channel check ---------- */
const fullName = f => [f && f.first_name, f && f.last_name].filter(Boolean).join(' ') || (f && f.username) || '';
export async function touch(env, chat, from, key) {
  const now = iso(), d = tday(Date.now());
  await qr(env, `INSERT INTO users (chat_id, name, username, first, seen) VALUES (?1, ?2, ?3, ?4, ?4)
    ON CONFLICT(chat_id) DO UPDATE SET name = ?2, username = ?3, seen = ?4, first = COALESCE(first, ?4)`, chat, fullName(from), (from && from.username) || null, now);
  await qr(env, 'INSERT OR IGNORE INTO daily (day, chat_id) VALUES (?1, ?2)', d, chat);
  if (key) await qr(env, 'INSERT INTO uses (day, k, n) VALUES (?1, ?2, 1) ON CONFLICT(day, k) DO UPDATE SET n = n + 1', d, key);
}
const MEMBER = ['creator', 'administrator', 'member'];
// 'ok' | 'no' (never confirmed / not a member) | 'paused' (was a member, left) | 'err' (Telegram did not answer: nothing changes)
export async function access(env, chat, from, fresh = false) {
  if (await isAdmin(env, from)) return 'ok';
  const s = await q1(env, 'SELECT sub_ok, sub_chk, left_at FROM users WHERE chat_id = ?1', chat);
  if (!fresh && s && s.sub_chk && Date.now() - Date.parse(s.sub_chk) < 10 * 60e3 && s.sub_ok != null) return s.sub_ok === 1 ? 'ok' : s.left_at ? 'paused' : 'no';
  const r = await tg(env, 'getChatMember', { chat_id: CHAN, user_id: from.id });
  let member = null;
  if (r.ok) member = MEMBER.includes(r.result.status) || (r.result.status === 'restricted' && r.result.is_member === true);
  else if (/user not found|PARTICIPANT_ID_INVALID|member not found/i.test(r.description || '')) member = false;
  if (member === null) return s && s.sub_ok === 1 ? 'ok' : 'err';   // a temporary error is never an unsubscription
  await setMember(env, chat, member);
  return member ? 'ok' : (s && (s.sub_ok === 1 || s.left_at) ? 'paused' : 'no');
}
async function setMember(env, chat, member) {
  await qr(env, `UPDATE users SET sub_ok = ?2, sub_chk = ?3, sub_at = CASE WHEN ?2 = 1 AND COALESCE(sub_ok, 0) <> 1 THEN ?3 ELSE sub_at END,
    left_at = CASE WHEN ?2 = 0 AND sub_ok = 1 THEN ?3 ELSE left_at END WHERE chat_id = ?1`, chat, member ? 1 : 0, iso());
}
export function prefsOf(r) { return { cats: (r && r.cats || '').split(',').filter(c => ALLCATS.includes(c)), terr: (r && r.terr || '').split(',').filter(t => TERRS.includes(t)), dh: r && r.dh != null ? r.dh : null }; }
const getPrefs = async (env, chat) => prefsOf(await q1(env, 'SELECT * FROM prefs WHERE chat_id = ?1', chat));
async function savePrefs(env, chat, P) {
  return qr(env, 'INSERT INTO prefs (chat_id, cats, terr, dh, upd) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT(chat_id) DO UPDATE SET cats = ?2, terr = ?3, dh = ?4, upd = ?5',
    chat, P.cats.join(','), P.terr.join(','), P.dh, iso());
}

/* ---------- admins: by Telegram user ID ---------- */
export async function adminIds(env) {
  const s = new Set(String(env.ADMIN_IDS || '').split(/[,\s]+/).filter(x => /^\d+$/.test(x)));
  const o = await kv(env, 'admin'); if (o && /^\d+$/.test(o)) s.add(o); return [...s];
}
export async function isAdmin(env, from) { return !!(from && from.id && (await adminIds(env)).includes(String(from.id))); }

/* ---------- the command menus of Telegram ---------- */
export const CMDS = { ru: [['start', 'Главное меню'], ['region', 'Погода по районам'], ['today', 'Погода на сегодня'], ['tomorrow', 'Погода на завтра'], ['mountains', 'Погода в горах'],
  ['favorites', 'Мои места'], ['notifications', 'Уведомления'], ['settings', 'Настройки'], ['language', 'Сменить язык'], ['help', 'Помощь']],
uz: [['start', 'Bosh menyu'], ['region', 'Tumanlar bo‘yicha ob-havo'], ['today', 'Bugungi ob-havo'], ['tomorrow', 'Ertangi ob-havo'], ['mountains', 'Tog‘larda ob-havo'],
  ['favorites', 'Mening joylarim'], ['notifications', 'Bildirishnomalar'], ['settings', 'Sozlamalar'], ['language', 'Tilni almashtirish'], ['help', 'Yordam']] };
export const ADMIN_CMDS = [['admin', '🛡️ Панель администратора'], ['users', 'Пользователи'], ['dyn', 'Активность по дням'], ['searches', 'Популярные запросы'],
  ['accuracy', 'Точность прогнозов'], ['chan', 'Публикации канала'], ['schedule', 'Расписание'], ['status', 'Состояние сервера'], ['errors', 'Журнал ошибок'],
  ['broadcast', 'Рассылка'], ['changes', 'Последние изменения'], ['yt', 'Видеообзор для YouTube'], ['backup', 'Резервная копия базы']];
const cmdList = a => a.map(([command, description]) => ({ command, description }));
export const CMD_VER = 'cmds-2026-12-23-2';
export async function setupCommands(env, force = false) {
  if (!force && (await kv(env, 'cmds_ver')) === CMD_VER) return 'kept';
  const R = [];
  for (const type of ['all_private_chats', 'all_group_chats', 'all_chat_administrators']) for (const lc of ['', 'uz', 'ru', 'en']) R.push(await tg(env, 'deleteMyCommands', { scope: { type }, ...(lc ? { language_code: lc } : {}) }));
  R.push(await tg(env, 'deleteMyCommands', { scope: { type: 'default' }, language_code: 'en' }));
  R.push(await tg(env, 'setMyCommands', { scope: { type: 'default' }, commands: cmdList(CMDS.ru) }));
  R.push(await tg(env, 'setMyCommands', { scope: { type: 'default' }, language_code: 'ru', commands: cmdList(CMDS.ru) }));
  R.push(await tg(env, 'setMyCommands', { scope: { type: 'default' }, language_code: 'uz', commands: cmdList(CMDS.uz) }));
  for (const id of await adminIds(env)) R.push(await adminCommands(env, id));
  await tg(env, 'setChatMenuButton', { menu_button: { type: 'commands' } });
  const ok = R.every(r => r && r.ok); if (ok) await kv(env, 'cmds_ver', CMD_VER); return ok ? 'set' : 'partly';
}
async function adminCommands(env, id, L = 'ru') { return tg(env, 'setMyCommands', { scope: { type: 'chat', chat_id: Number(id) }, commands: cmdList([...CMDS[L], ...ADMIN_CMDS]) }); }
async function userCommands(env, chat, L, from) {   // the descriptions follow the language the user chose
  if (await isAdmin(env, from)) return adminCommands(env, chat, L);
  return tg(env, 'setMyCommands', { scope: { type: 'chat', chat_id: Number(chat) }, commands: cmdList(CMDS[L]) });
}
// the webhook: a secret token, so that only Telegram can call the bot; the channel's join/leave updates (chat_member) for the pause/resume
export async function setupWebhook(env, force = false) {
  if (!force && (await kv(env, 'wh_ver')) === 'wh-1') return 'kept';
  const I = await tg(env, 'getWebhookInfo', {}); if (!I.ok || !I.result.url) return 'no webhook url';
  const sec = (await kv(env, 'wh_secret')) || [...crypto.getRandomValues(new Uint8Array(24))].map(x => x.toString(16).padStart(2, '0')).join('');
  await kv(env, 'wh_secret', sec); WH.delete(env.DB);
  const r = await tg(env, 'setWebhook', { url: I.result.url, secret_token: sec, allowed_updates: ['message', 'callback_query', 'chat_member', 'my_chat_member'] });
  if (r.ok) { await kv(env, 'wh_ver', 'wh-1'); return 'set'; }
  await kv(env, 'wh_secret', ''); WH.delete(env.DB); return 'error: ' + r.description;
}
const WH = new WeakMap();   // the secret, memoised per instance and database binding
async function whSecret(env) { if (!WH.has(env.DB)) WH.set(env.DB, (await kv(env, 'wh_secret')) || ''); return WH.get(env.DB); }

/* ---------- confirmations: a one-time token, 10 minutes ---------- */
async function confirmBox(env, chat, mid, text, action, arg = '') {
  const t = [...crypto.getRandomValues(new Uint8Array(6))].map(x => x.toString(16).padStart(2, '0')).join('');
  await kv(env, 'cf_' + t, JSON.stringify({ action, arg, exp: Date.now() + 600e3 }));
  return show(env, chat, 'ru', { text: `❓ <b>Подтвердите действие</b>\n${text}`, kb: [[b('✅ Подтвердить', `AC:${t}`), b('✖ Отмена', 'A:home')]] }, mid);
}

/* ---------- the admin panel (Russian, the owner's language) ---------- */
const ADM_KB = [[b('👥 Пользователи', 'A:users'), b('📊 Активность', 'A:act')], [b('🔎 Популярные запросы', 'A:pop'), b('🎯 Точность прогнозов', 'A:acc')],
  [b('📢 Управление публикациями', 'A:pub'), b('🔔 Рассылка', 'A:bc')], [b('🌐 Данные ECMWF', 'A:data'), b('🔄 Обновить прогнозы', 'A:build')],
  [b('🗓 Расписание', 'A:sched'), b('🖼 Материалы', 'A:mat')], [b('🖥 Состояние сервера', 'A:srv'), b('⚠️ Журнал ошибок', 'A:err')],
  [b('📈 Статистика канала', 'A:chan'), b('⚙️ Настройки бота', 'A:set')], [b('🎬 Видео и данные', 'A:vid'), b('💾 Резервная копия базы', 'A:bk')], [b('🏠 Главное меню', 'h:ru')]];
const back = [[b('⬅️ Панель', 'A:home'), b('🏠 Главное меню', 'h:ru')]];
const ago = (d, n) => new Date(Date.now() - n * 864e5).toISOString().slice(0, d ? 10 : 19);
const num = v => (v == null ? '—' : String(v));
const WF = { districts: ['districts.yml', { force: 'yes' }, 'Погода по районам (все районы)'], short_day: ['short.yml', { when: 'day' }, 'Погода сегодня · день'], short_night: ['short.yml', { when: 'night' }, 'Погода сегодня · ночь'],
  fog_am: ['fog.yml', { slot: 'am' }, 'Туман · утро'], fog_pm: ['fog.yml', { slot: 'pm' }, 'Туман · вечер'], mountains: ['mountains.yml', { branch: 'mountains' }, 'Погода в горах'],
  weekly: ['weekly.yml', { week: 'auto', publish: 'false' }, 'Недельные карты (без публикации)'],
  radar: ['radar.yml', { force: 'yes' }, 'Видео Узбекистана (10 роликов)'], world: ['world.yml', { force: 'yes' }, 'Видео мира, Европы, Азии (18 роликов)'],
  tempmap: ['tempmap.yml', { force: 'yes', mode: 'fact' }, 'Карта фактической температуры'] };
const POSTS = [['films', 'Видео (Узбекистан 09:00–10:20, вс 12:00 / 12:02; мир 11:00–12:40)', 'film_post_'], ['world', 'Видео мира, Европы, Азии (11:00–12:40)', 'film_post_'], ['temp', 'Карта температуры 08:30 / 14:30 / 20:30', 'temp_post_'], ['short', 'Погода сегодня (день/ночь)', 'short_post_w_'], ['fog', 'Туман 08:00 / 20:00', 'fog_post_'], ['mtn', 'Горы 09:00', 'mtn_post_'], ['week', 'Неделя (суббота)', 'week_post_']];
async function gh(env, path, o = {}) {
  const tok = env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN;
  const r = await fetch(`https://api.github.com/repos/${REPO}/${path}`, { ...o, headers: { accept: 'application/vnd.github+json', 'user-agent': 'osmon-bot', ...(tok ? { authorization: `Bearer ${tok}` } : {}), ...(o.body ? { 'content-type': 'application/json' } : {}) } }).catch(e => ({ ok: false, status: String(e) }));
  return r;
}
async function runWf(env, wf, inputs) { const r = await gh(env, `actions/workflows/${wf}/dispatches`, { method: 'POST', body: JSON.stringify({ ref: 'main', inputs }) }); return r.ok ? 'запущено ✓' : `ошибка GitHub ${r.status}`; }
async function lastModified(url) { const r = await fetch(url, { method: 'HEAD' }).catch(() => null); return r && r.ok ? (r.headers.get('last-modified') || 'есть') : null; }
const ECMWF = 'https://data.ecmwf.int/forecasts';
export async function ecmwfStatus(now = Date.now()) {   // the newest published runs: IFS 0.1°, IFS 0.25°, AIFS (ECMWF's own server, HEAD of the last step's index)
  const out = []; let r0 = new Date(now); r0.setUTCMinutes(0, 0, 0); r0 = new Date(r0.getTime() - (r0.getUTCHours() % 6) * 3600e3);
  const z = n => String(n).padStart(2, '0'), day = d => `${d.getUTCFullYear()}${z(d.getUTCMonth() + 1)}${z(d.getUTCDate())}`;
  for (const [name, path, last] of [['IFS 0,1°', 'ifs/0p1/oper', h => (h % 12 ? 90 : 360)], ['IFS 0,25°', 'ifs/0p25/oper', h => (h % 12 ? 90 : 360)], ['AIFS 0,25°', 'aifs-single/0p25/oper', () => 360]]) {
    let found = null;
    for (let k = 0; k < 8 && !found; k++) {
      const run = new Date(r0.getTime() - k * 6 * 3600e3), H = run.getUTCHours(), st = last(H);
      const tail = path.startsWith('ifs/0p1') ? '-oper-fc-sfc' : '-oper-fc';
      const lm = await lastModified(`${ECMWF}/${day(run)}/${z(H)}z/${path}/${day(run)}${z(H)}0000-${st}h${tail}.index`);
      if (lm) found = `${z(run.getUTCDate())}.${z(run.getUTCMonth() + 1)} ${z(H)} UTC (до ${st} ч), опубликован ${lm === 'есть' ? '' : tash(new Date(lm).toISOString())}`;
    }
    out.push(`• ${name}: ${found || 'не найден за 48 ч'}`);
  }
  return out;
}
export async function adminView(env, sec, chat, mid, arg) {
  const S = (text, kb = back) => show(env, chat, 'ru', { text, kb }, mid);
  if (sec === 'home') return S(`🛡️ <b>Osmon · Панель администратора</b>\nДоступ только владельцу бота · версия ${VERSION}`, ADM_KB);
  if (sec === 'users') {
    const n = await q1(env, 'SELECT COUNT(*) AS n FROM users'), lang = await qa(env, 'SELECT lang, COUNT(*) AS n FROM osmon_lang GROUP BY lang') || [];
    const nw = async d => (await q1(env, 'SELECT COUNT(*) AS n FROM users WHERE first >= ?1', ago(0, d)) || {}).n;
    const sb = await q1(env, 'SELECT SUM(CASE WHEN sub_ok = 1 THEN 1 ELSE 0 END) AS a, SUM(CASE WHEN sub_ok = 0 THEN 1 ELSE 0 END) AS b, SUM(CASE WHEN sub_ok IS NULL THEN 1 ELSE 0 END) AS c, SUM(CASE WHEN left_at IS NOT NULL AND sub_ok = 0 THEN 1 ELSE 0 END) AS l, SUM(COALESCE(blocked, 0)) AS k FROM users') || {};
    return S(`👥 <b>Пользователи</b>\nВсего в базе: <b>${num(n && n.n)}</b>\nНовые: за день ${num(await nw(1))} · за неделю ${num(await nw(7))} · за месяц ${num(await nw(30))}\n\n` +
      `📣 Канал: подписаны ${num(sb.a)} · не подписаны ${num(sb.b)} (из них отписались ${num(sb.l)}) · ещё не проверялись ${num(sb.c)}\n🚫 Заблокировали бота: ${num(sb.k)}\n\n` +
      `🌐 Язык: ${lang.map(x => `${x.lang === 'uz' ? 'узбекский' : x.lang === 'ru' ? 'русский' : x.lang} ${x.n}`).join(' · ') || '—'}\n<i>«Новые» — по дате первого обращения (у записей до 22.12.2026 она может отсутствовать).</i>`,
      [[b('📄 Список (CSV, 6 месяцев)', 'A:ucsv')], ...back]);
  }
  if (sec === 'ucsv') return usersCsv(env, chat);
  if (sec === 'act') {
    const a = async d => (await q1(env, 'SELECT COUNT(DISTINCT chat_id) AS n FROM daily WHERE day >= ?1', ago(1, d - 1)) || {}).n;
    const days = await qa(env, 'SELECT day, COUNT(*) AS n FROM daily GROUP BY day ORDER BY day DESC LIMIT 14') || [];
    const mx = Math.max(1, ...days.map(x => x.n));
    return S(`📊 <b>Активность</b> (уникальные пользователи)\nСегодня ${num(await a(1))} · 7 дней ${num(await a(7))} · 30 дней ${num(await a(30))}\n\n` +
      (days.map(x => `${x.day.slice(8)}.${x.day.slice(5, 7)} ${'▇'.repeat(Math.max(1, Math.round(x.n / mx * 12)))} ${x.n}`).join('\n') || 'нет данных'));
  }
  if (sec === 'pop') {
    const top = await qa(env, 'SELECT k, SUM(n) AS n FROM uses WHERE day >= ?1 GROUP BY k ORDER BY n DESC LIMIT 15', ago(1, 7)) || [];
    const se = await qa(env, 'SELECT q, SUM(n) AS n FROM searches WHERE day >= ?1 GROUP BY q ORDER BY n DESC LIMIT 10', ago(1, 7)) || [];
    return S(`🔎 <b>Популярные запросы</b> · 7 дней\n<b>Кнопки и команды:</b>\n${top.map((x, i) => `${i + 1}. ${esc(USE_NAMES[x.k] || x.k)} — ${x.n}`).join('\n') || 'нет данных'}\n\n` +
      `<b>Поиск мест:</b>\n${se.map((x, i) => `${i + 1}. ${esc(x.q)} — ${x.n}`).join('\n') || 'нет запросов (поиск по районам ещё не запущен)'}\n\n<b>Популярные районы:</b> появятся после запуска «Погоды по районам».`);
  }
  if (sec === 'acc') return S('🎯 <b>Точность прогнозов</b>\nПроверка не ведётся: архив сравнения «прогноз — факт» (prob/verify) удалён при сбросе 22.12.2026, а новый сбор наблюдений (METAR/SYNOP по Узбекистану) ещё не включён.\n\nПосле включения сбора здесь появятся: ошибка температуры, доля верных «осадки / нет», туман по аэропортам — за 7 и 30 дней. Выдуманных значений бот не показывает.');
  if (sec === 'pub') {
    const d = tday(Date.now()), L = [];
    for (const [id, name, pre] of POSTS) {
      const rows = await qa(env, "SELECT k, v FROM meta WHERE k LIKE ?1 ORDER BY k DESC LIMIT 3", `${pre}%`) || [];
      const off = (await kv(env, `post_off_${id}`)) === '1';
      L.push(`${off ? '⏸' : '▶️'} <b>${name}</b>${off ? ' — на паузе' : ''}\n${rows.map(r => `   ${esc(r.k.slice(pre.length))}: ${r.v && r.v !== 'sending' ? '✓ ' + tash(r.v) : r.v === 'sending' ? '⏳ отправляется' : '—'}`).join('\n') || '   публикаций ещё не было'}`);
    }
    return S(`📢 <b>Публикации канала</b> · сегодня ${d}\n\n${L.join('\n\n')}`, [[b('🔁 Проверить и опубликовать готовое', 'A:repost')], [b('🗑 Удалить публикацию', 'A:del')], [b('🗓 Пауза / расписание', 'A:sched')], ...back]);
  }
  if (sec === 'repost') return confirmBox(env, chat, mid, 'Запустить публикацию готовых материалов сейчас (только в их окна: туман 08–10 / 20–22, горы 09–11, погода сегодня, неделя). Уже опубликованное повторно не уйдёт.', 'repost');
  if (sec === 'del') {
    const rows = await qa(env, "SELECT k, v FROM meta WHERE k LIKE 'msg_%' ORDER BY k DESC LIMIT 8") || [];
    if (!rows.length) return S('🗑 Нет публикаций с сохранёнными номерами сообщений (номера сохраняются для постов, сделанных этой версией бота).', [[b('⬅️ Публикации', 'A:pub')], ...back]);
    return S('🗑 <b>Удалить публикацию из канала</b>\nВыберите пост (потребуется подтверждение):', [...rows.map(r => [b(`🗑 ${r.k.slice(4)}`, `A:delx:${r.k.slice(4)}`)]), [b('⬅️ Публикации', 'A:pub')], ...back]);
  }
  if (sec === 'delx') return confirmBox(env, chat, mid, `Удалить из канала @${CHAN_USER} публикацию <b>${esc(arg)}</b>? Это действие необратимо.`, 'del', arg);
  if (sec === 'bc') {
    await qr(env, 'UPDATE users SET mode = ?2 WHERE chat_id = ?1', chat, 'bc');
    return S('🔔 <b>Рассылка</b>\nОтправьте мне текст рассылки одним сообщением (можно с форматированием). Я покажу предпросмотр и попрошу подтверждение.\n/cancel — отмена.');
  }
  if (sec === 'data') {
    const metas = [['Погода сегодня', FILES.shortMeta()], ['Неделя', FILES.weekMeta()], ['Туман', FILES.fogMeta()], ['Горы', FILES.mtnMeta()]];
    const L = [];
    for (const [n, url] of metas) { const M = await getJson(url); L.push(`• ${n}: ${M ? `прогон ${M.run ? esc(utc(String(M.run).replace(/T(\d\d)Z$/, 'T$1:00Z'))) : '—'} · собрано ${M.made ? tash(M.made) : '—'}${M.res ? ` · ${M.res === '0p25' ? '0,25°' : '0,1°'}` : ''}` : 'нет файла'}`); }
    return S(`🌐 <b>Данные ECMWF</b>\n<b>Последние опубликованные прогоны (data.ecmwf.int):</b>\n${(await ecmwfStatus()).join('\n')}\n\n<b>Что использовано в материалах:</b>\n${L.join('\n')}\n\n<i>AIFS используется в тумане как дополнительная модель (0,25°, шаг 6 ч).</i>`);
  }
  if (sec === 'build') return S('🔄 <b>Обновить прогнозы</b>\nСборка на GitHub Actions по свежим данным ECMWF. Сборка не публикует в канал — публикация идёт в своё окно.',
    [...Object.entries(WF).map(([id, w]) => [b(`▶️ ${w[2]}`, `A:run:${id}`)]), ...back]);
  if (sec === 'run' && WF[arg]) return S(`🔄 ${WF[arg][2]}: ${await runWf(env, WF[arg][0], WF[arg][1])}\nСостояние — в «🖥 Состояние сервера» / GitHub Actions.`, [[b('⬅️ Обновить прогнозы', 'A:build')], ...back]);
  if (sec === 'sched') {
    const L = []; for (const j of JOBS) { const at = await jobAt(env, j), off = (await kv(env, `job_off_${j.id}`)) === '1'; L.push(`${off ? '⏸' : '▶️'} ${j.id} — сборка в ${at}${off ? ' (пауза)' : ''}`); }
    const P = []; for (const [id, name] of POSTS) P.push(`${(await kv(env, `post_off_${id}`)) === '1' ? '⏸' : '▶️'} ${name}`);
    return S(`🗓 <b>Расписание</b> (Ташкент)\n<b>Сборки:</b>\n${L.join('\n')}\n\n<b>Публикации:</b>\n${P.join('\n')}\n<i>Окна публикаций утверждены: туман 08:00 и 20:00, горы 09:00.</i>`,
      [...JOBS.map(j => [b(`⏯ ${j.id}`, `A:jt:${j.id}`), b('−30 мин', `A:jm:${j.id}`), b('+30 мин', `A:jp:${j.id}`)]), ...POSTS.map(([id, name]) => [b(`⏯ Публикация: ${name}`, `A:pt:${id}`)]), ...back]);
  }
  if (sec === 'jt' || sec === 'jm' || sec === 'jp' || sec === 'pt') {
    const j = JOBS.find(x => x.id === arg), p = POSTS.find(x => x[0] === arg); if (!j && !p) return adminView(env, 'sched', chat, mid);
    if (sec === 'pt') { const off = (await kv(env, `post_off_${arg}`)) === '1'; return confirmBox(env, chat, mid, `${off ? 'Возобновить' : 'Поставить на паузу'} публикацию «${p[1]}»?`, 'post_off', `${arg}:${off ? '0' : '1'}`); }
    if (sec === 'jt') { const off = (await kv(env, `job_off_${arg}`)) === '1'; return confirmBox(env, chat, mid, `${off ? 'Возобновить' : 'Поставить на паузу'} сборку «${arg}»?`, 'job_off', `${arg}:${off ? '0' : '1'}`); }
    const at = await jobAt(env, j), [H, M] = at.split(':').map(Number), t = (H * 60 + M + (sec === 'jp' ? 30 : -30) + 1440) % 1440, nt = `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
    return confirmBox(env, chat, mid, `Перенести сборку «${arg}» с ${at} на ${nt}?`, 'job_at', `${arg}:${nt}`);
  }
  if (sec === 'mat') return S('🖼 <b>Материалы</b>\nПредпросмотр последних собранных материалов (придут сюда, в канал ничего не уходит):',
    [[b('🌤 Погода сегодня', 'n:ru'), b('📅 Неделя', 'k:ru')], [b('🌫 Туман', 'f:ru'), b('⛰️ Горы', 'm:ru')], [b('🔄 Собрать заново', 'A:build')], ...back]);
  if (sec === 'vid') {   // the films and their ECMWF data (the owner, 24.12.2026)
    const E = JSON.parse((await kv(env, 'ecmwf_seen')) || '{}'), now = Date.now(), lines = [];
    for (const [set, name, wf] of [['uz', 'Узбекистан', 'radar.yml'], ['world', 'Мир · Европа · Азия', 'world.yml']]) {
      const M = await getJson(set === 'uz' ? FILES.filmMeta() : FILES.wmeta('world')), r = await gh(env, `actions/workflows/${wf}/runs?per_page=1`), R = r.ok ? ((await r.json()).workflow_runs || [])[0] : null;
      lines.push(`<b>${name}</b>`);
      lines.push(`• Прогон в роликах: ${M && M.run ? `${esc(M.run)} (${Math.round((now - Date.parse(M.run)) / 3600e3)} ч назад), ${M.res === '0p1' ? '0,1°' : '0,25°'}` : '—'} · собран ${M && M.made ? tash(M.made) : '—'}`);
      lines.push(`• Источник: ${M && M.source && !/data\.ecmwf\.int/.test(M.source) ? '⚠️ резервное зеркало ' + esc(M.source.split('/')[2]) : 'data.ecmwf.int'}`);
      lines.push(`• На сервере ECMWF: ${esc(E[set] || '—')}${E[set + '_src'] && !/data\.ecmwf/.test(E[set + '_src']) ? ' (зеркало)' : ''} · запуск сборки: ${E[set + '_disp'] ? (E[set + '_disp'] === 'failed' ? '✗ не удалось' : tash(E[set + '_disp'])) : '—'}`);
      lines.push(`• Сборка GitHub: ${R ? `${R.status === 'completed' ? (R.conclusion === 'success' ? '✓' : '✗ ' + esc(R.conclusion || '')) : '⏳ ' + esc(R.status)} · ${tash(R.created_at)}` : '—'}`);
      if (M && M.films) lines.push('• Ролики: ' + M.films.map(f => `${f.kind} ${f.per} ${f.fallback ? '↩︎' : '✓'}`).join(', ') + (M.films.some(f => f.fallback) ? '\n  <i>↩︎ — новый не прошёл проверку, оставлен предыдущий корректный</i>' : ''));
      lines.push('');
    }
    const t = new Date(now + 5 * 3600e3), m0 = t.getUTCHours() * 60 + t.getUTCMinutes(), sun = t.getUTCDay() === 0, wOff = (await kv(env, 'post_off_world')) !== '0';
    const next = FILM_PLAN.filter(p => (p.sun === undefined || p.sun === sun) && p.h * 60 + p.m > m0 && !(p.terr !== 'uz' && wOff))[0];
    lines.push(`<b>Следующая публикация</b>: ${next ? `${next.h}:${String(next.m).padStart(2, '0')} — ${next.id}` : 'завтра 09:00 — uz_cloud'}${wOff ? '\n<i>Мир, Европа, Азия — на паузе (Расписание → ⏯)</i>' : ''}`);
    lines.push(`<b>Проверка ECMWF</b>: ${E.checked ? tash(E.checked) : '—'}${E.err ? ' · ⚠️ ' + esc(E.err) : ' · ошибок нет'}`);
    const B = JSON.parse((await kv(env, 'build_status')) || '{}');
    lines.push('', `<b>Все сборки</b> (проверено ${B.checked ? tash(B.checked) : '—'}):`);
    for (const [wf, name, times] of BUILDS) {
      const x = B[wf], st = !x ? '—' : x.status !== 'completed' ? `⏳ идёт (попытка ${x.attempt})` : x.conclusion === 'success' ? '✓' : `✗ ${esc(x.conclusion || '')} (попытка ${x.attempt}${x.attempt < 4 ? ', будет повтор' : ', окончательно'})`;
      lines.push(`• ${esc(name)}: ${st}${x ? ' · ' + tash(x.upd || x.at) : ''} · успешно ${x && x.last_ok ? tash(x.last_ok) : '—'} · следующая ${tash(nextBuild(times, now))}`);
    }
    return S(lines.join('\n'), [[b('🔁 Обновить сегодняшние видео в канале', 'A:filmfix')], [b('🔄 Пересобрать видео Узбекистана', 'A:run:radar')], [b('🔄 Пересобрать видео мира, Европы, Азии', 'A:run:world')], [b('🔄 Другие сборки', 'A:build')], ...back]);
  }
  if (sec === 'filmfix') {   // today's channel films → the newest checked set and its text, in place (refreshFilms, one post per 10 minutes)
    await kv(env, `film_refresh_${tday(Date.now())}`, '1');
    return S('🔁 <b>Сегодняшние видео в канале</b>\nПосты будут обновлены на месте (тот же пост, те же кнопки): новый проверенный ролик и его текст — по одному посту каждые 10 минут. О каждом придёт сообщение.', [[b('⬅️ Видео и данные', 'A:vid')], ...back]);
  }
  if (sec === 'srv') {
    const t0 = Date.now(), ok = await q1(env, 'SELECT 1 AS x'), dbms = Date.now() - t0;
    const I = await tg(env, 'getWebhookInfo', {}), w = I.ok ? I.result : {};
    const qn = await q1(env, 'SELECT SUM(CASE WHEN sent IS NULL AND err IS NULL THEN 1 ELSE 0 END) AS w, SUM(CASE WHEN sent >= ?1 THEN 1 ELSE 0 END) AS s FROM outq', ago(0, 1)) || {};
    const e24 = await q1(env, 'SELECT COUNT(*) AS n FROM errlog WHERE t >= ?1', ago(0, 1)), tick = await kv(env, 'tick');
    const host = w.url ? (() => { try { return new URL(w.url).host; } catch (e) { return '?'; } })() : '—';
    return S(`🖥 <b>Состояние сервера</b>\nВерсия бота: <b>${VERSION}</b> (Cloudflare Worker osmon-bot)\nБаза D1: ${ok ? `✓ ${dbms} мс` : '✗ недоступна'}\nПоследний запуск по расписанию: ${tick ? tash(tick) : '—'}\n\n` +
      `<b>Вебхук Telegram</b>: ${esc(host)}\nВ очереди Telegram: ${num(w.pending_update_count)}\nПоследняя ошибка доставки: ${w.last_error_message ? esc(w.last_error_message) + ' · ' + tash(new Date(w.last_error_date * 1000).toISOString()) : 'нет'}\n` +
      `Типы обновлений: ${esc((w.allowed_updates || ['все по умолчанию']).join(', '))}\nСекретный токен вебхука: ${(await whSecret(env)) ? '✓ включён' : '✗ не включён'}\n` +
      `<i>Вебхук и опрос getUpdates не работают одновременно: пока вебхук установлен, второй экземпляр бота с getUpdates получает ошибку и обновлений не получает.</i>\n\n` +
      `<b>Очередь уведомлений</b>: ждут ${num(qn.w)} · отправлено за сутки ${num(qn.s)}\nОшибок за сутки: ${num(e24 && e24.n)}\nТокен запуска сборок GitHub: ${env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN ? '✓' : '✗ нет'}`);
  }
  if (sec === 'err') {
    const rows = await qa(env, 'SELECT t, src, msg FROM errlog ORDER BY id DESC LIMIT 15') || [];
    return S(`⚠️ <b>Журнал ошибок</b> (последние 15)\n\n${rows.map(r => `${tash(r.t)} · <b>${esc(r.src)}</b>\n<code>${esc(r.msg.split('\n')[0].slice(0, 180))}</code>`).join('\n\n') || 'Ошибок нет ✓'}`);
  }
  if (sec === 'chan') {
    const mc = await tg(env, 'getChatMemberCount', { chat_id: CHAN }), d7 = ago(0, 7);
    const posts = await qa(env, "SELECT k, v FROM meta WHERE (k LIKE 'fog_post_%' OR k LIKE 'mtn_post_%' OR k LIKE 'short_post_w_%' OR k LIKE 'week_post_%') AND v >= ?1 ORDER BY v DESC", d7) || [];
    const sent = await qa(env, 'SELECT kind, COUNT(*) AS n FROM outq WHERE sent >= ?1 GROUP BY kind', d7) || [];
    const pr = await qa(env, 'SELECT cats, dh FROM prefs') || [], cnt = {}; let dly = 0;
    for (const r of pr) { for (const c of prefsOf(r).cats) cnt[c] = (cnt[c] || 0) + 1; if (r.dh != null) dly++; }
    return S(`📈 <b>Статистика канала</b> @${CHAN_USER}\nПодписчиков: <b>${mc.ok ? mc.result : '— (' + esc(mc.description || 'нет ответа') + ')'}</b>\nПубликаций за 7 дней: ${posts.length}\n` +
      `${posts.slice(0, 10).map(p => `• ${esc(p.k.replace(/_post_(w_)?/, ' '))} — ${tash(p.v)}`).join('\n')}\n\n🔔 <b>Уведомления</b>\nПодписки по категориям: ${ALLCATS.filter(c => cnt[c]).map(c => `${CL.ru[c]} ${cnt[c]}`).join(' · ') || 'пока нет'}\n` +
      `Ежедневный прогноз: ${dly}\nОтправлено за 7 дней: ${sent.map(s => `${({ post: 'о публикациях', daily: 'ежедневных', bc: 'рассылки' })[s.kind] || s.kind} ${s.n}`).join(' · ') || '0'}`);
  }
  if (sec === 'set') {
    const ids = await adminIds(env);
    return S(`⚙️ <b>Настройки бота</b>\nАдминистраторы (Telegram user ID): ${ids.map(x => `<code>${x}</code>`).join(', ') || '—'}\n<i>Список задаётся переменной ADMIN_IDS воркера; владелец, сохранённый ранее в базе, остаётся администратором.</i>\nМеню команд: ${(await kv(env, 'cmds_ver')) === CMD_VER ? '✓ актуально' : '⏳ не обновлено'}\nИмя бота: ${BOT_NAME}`,
      [[b('🔄 Обновить меню команд', 'A:cmds')], [b('🔗 Перенастроить вебхук', 'A:wh')], ...back]);
  }
  if (sec === 'bk') {   // the copy is made on GitHub (backup.yml: the official Cloudflare export, restored and checked) — the bot's own copy was cut off by Cloudflare's limits (25.12.2026)
    const ok = await ghDispatch(env, 'backup.yml', {}), B = JSON.parse((await kv(env, 'build_status')) || '{}')['backup.yml'];
    if (!ok) {   // no GitHub token: the bot's own copy, as before (queued for the schedule)
      const q = JSON.parse((await kv(env, 'backup_req')) || 'null'); if (!q) await kv(env, 'backup_req', JSON.stringify({ chat, at: iso() }));
      return S(`💾 <b>Резервная копия базы</b>\n${q ? 'Копия уже в очереди' : 'Копия поставлена в очередь'}: файлы придут сюда в течение 10 минут (по частям до 50 МБ), затем итог с проверкой восстановления.\n<i>Запуск копии на GitHub недоступен (нет токена).</i>`);
    }
    return S(`💾 <b>Резервная копия базы</b>\n${ok ? '✓ Копия запущена: файлы и итог с проверкой восстановления придут сюда через 2–5 минут.' : '✗ Не удалось запустить копию (нет токена GitHub) — она сделается ночью по расписанию.'}\nСпособ: официальная выгрузка Cloudflare D1 → разворачивание во временной базе → сверка строк по каждой таблице.\n🔄 Автоматическая копия: каждый день в 04:00 (Ташкент), приходит сюда же.` +
      (B ? `\n\nПоследняя копия: ${B.status !== 'completed' ? '⏳ идёт' : B.conclusion === 'success' ? '✓' : '✗ ' + esc(B.conclusion || '')} · ${tash(B.upd || B.at)}` : ''));
  }
  if (sec === 'cmds') return S(`🔄 Меню команд: ${await setupCommands(env, true)}`, [[b('⬅️ Настройки', 'A:set')], ...back]);
  if (sec === 'wh') return confirmBox(env, chat, mid, 'Перенастроить вебхук Telegram (тот же адрес, секретный токен, обновления канала)?', 'wh');
  return adminView(env, 'home', chat, mid);
}
const USE_NAMES = { 'cmd:start': '/start', 'cmd:today': '/today', 'cmd:region': '/region', 'cmd:mountains': '/mountains', h: 'Главное меню', t: 'Территория', l: 'Слой', v: 'Видео',
  w: 'Недельные карты', p: 'Карта недели', k: 'Прогноз на неделю', f: 'Туман', m: 'Горы', n: 'Погода сегодня', D: 'Погода по районам', F: 'Мои места', N: 'Уведомления', S: 'Настройки', I: 'О сервисе' };
async function usersCsv(env, chat) {
  const rows = await qa(env, 'SELECT * FROM users WHERE seen > ?1 ORDER BY seen DESC', ago(0, 183)) || [];
  const q = v => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`;
  const csv = '\ufeff' + [['№', 'Имя', 'Username', 'ID', 'Язык', 'Канал', 'Первый раз', 'Последний раз'].map(q).join(';'),
    ...rows.map((x, i) => [i + 1, x.name, x.username ? '@' + x.username : '', x.chat_id, x.lang, x.sub_ok === 1 ? 'подписан' : x.sub_ok === 0 ? 'нет' : '', x.first ? tash(x.first) : '', x.seen ? tash(x.seen) : ''].map(q).join(';'))].join('\r\n');
  const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', `👥 Пользователи за 6 месяцев: ${rows.length}`);
  fd.append('document', new Blob([csv], { type: 'text/csv' }), `osmon_users_${tday(Date.now())}.csv`);
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd }).catch(() => null);
  return r ? r.json().catch(() => ({ ok: false })) : { ok: false };
}
async function jobAt(env, j) { const o = await kv(env, `job_at_${j.id}`); return o && /^\d\d:\d\d$/.test(o) ? o : `${String(j.at[0]).padStart(2, '0')}:${String(j.at[1]).padStart(2, '0')}`; }
async function doConfirmed(env, chat, mid, token) {
  const raw = await kv(env, 'cf_' + token); if (raw) await kv(env, 'cf_' + token, '');
  const c = raw ? JSON.parse(raw) : null; const S = text => show(env, chat, 'ru', { text, kb: back }, mid);
  if (!c || c.exp < Date.now()) return S('⌛ Подтверждение устарело или уже использовано. Повторите действие.');
  if (c.action === 'repost') { const r = []; for (const [n, f] of [['погода сегодня', postShort], ['неделя', postWeek], ['туман', postFog], ['горы', postMountains]]) r.push(`${n}: ${await f(env).catch(e => 'ошибка ' + e.message)}`); return S(`🔁 Результат:\n${r.map(x => '• ' + esc(x)).join('\n')}`); }
  if (c.action === 'del') {
    const ids = JSON.parse((await kv(env, 'msg_' + c.arg)) || '[]'); let ok = 0;
    for (const id of ids) { const r = await tg(env, 'deleteMessage', { chat_id: CHAN, message_id: id }); if (r.ok) ok++; }
    if (ok) await kv(env, 'msg_' + c.arg, ''); await qr(env, "DELETE FROM meta WHERE k = ?1 AND v = ''", 'msg_' + c.arg);
    return S(`🗑 ${esc(c.arg)}: удалено сообщений ${ok} из ${ids.length}${ok < ids.length ? ' (Telegram разрешает ботам удалять посты канала не старше 48 часов)' : ''}.`);
  }
  if (c.action === 'post_off' || c.action === 'job_off') { const [id, v] = c.arg.split(':'); await kv(env, `${c.action === 'post_off' ? 'post_off' : 'job_off'}_${id}`, v); return adminView(env, 'sched', chat, mid); }
  if (c.action === 'job_at') { const [id, ...t] = c.arg.split(':'); await kv(env, `job_at_${id}`, t.join(':')); return adminView(env, 'sched', chat, mid); }
  if (c.action === 'wh') { await kv(env, 'wh_ver', ''); return S(`🔗 Вебхук: ${esc(await setupWebhook(env, true))}`); }
  if (c.action === 'bc') {
    const B = JSON.parse((await kv(env, 'bc_draft')) || 'null'); if (!B) return S('Черновик рассылки не найден.');
    const rows = await qa(env, c.arg === 'subs' ? 'SELECT chat_id FROM users WHERE sub_ok = 1 AND COALESCE(blocked, 0) = 0' : 'SELECT chat_id FROM users WHERE COALESCE(blocked, 0) = 0') || [];
    const id = Date.now().toString(36);
    for (const r of rows) await qr(env, 'INSERT OR IGNORE INTO outq (dedup, chat_id, kind, body, made) VALUES (?1, ?2, ?3, ?4, ?5)', `bc:${id}:${r.chat_id}`, r.chat_id, 'bc',
      JSON.stringify({ method: 'copyMessage', params: { chat_id: r.chat_id, from_chat_id: B.chat, message_id: B.mid } }), iso());
    await kv(env, 'bc_draft', ''); return S(`🔔 Рассылка поставлена в очередь: ${rows.length} получателей. Отправка идёт с соблюдением лимитов Telegram (≈25 сообщений в секунду); итог — в «📈 Статистика канала».`);
  }
  return S('Неизвестное действие.');
}


/* ---------- «Погода по районам» (approved 23.12.2026): region → district or city → the card; my places; the personal daily forecast ---------- */
// The data: branch «dfc», rebuilt after every new ECMWF IFS run (districts.yml): index.json (the menus), r<N>.json (per place the 3-hourly series of
// 6 days and the 14 days), img/<id>_<kind>_<L>.jpg (7 days, the second week, 72 hours, meteogram). The texts are written here at the moment of the
// request, so the card's «now» is always now. Everything is the model's forecast for the centre's point — never observations, never the whole district.
const DFC = `${RAW}/dfc`;
export const REGION_ORDER = ['r13', 'r8', 'r9', 'r10', 'r7', 'r2', 'r1', 'r0', 'r12', 'r6', 'r11', 'r5', 'r4', 'r3'];   // by the car plate codes 01, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 85, 90, 95 (used for the order only)
const CENTRE = { r8: 'Нурафшан', r9: 'Гулистан', r10: 'Джизак', r7: 'Самарканд', r2: 'Фергана', r1: 'Наманган', r0: 'Андижан', r12: 'Карши', r6: 'Термез', r11: 'Бухара', r5: 'Навои', r4: 'Ургенч', r3: 'Нукус' };
const akey = s => String(s || '').toLowerCase().replace(/[‘ʻ'’`]/g, '').replace(/ё/g, 'е');
export function placesOrdered(r, L) { const c = r.places.filter(x => x.ru === CENTRE[r.id]); return [...c, ...r.places.filter(x => x.ru !== CENTRE[r.id]).sort((a, z) => akey(a[L]).localeCompare(akey(z[L]), L === 'ru' ? 'ru' : 'uz'))]; }
const DMEMO = new WeakMap();   // per database binding (one in production), two minutes
async function dget(env, path) {
  if (!DMEMO.has(env.DB)) DMEMO.set(env.DB, new Map()); const M = DMEMO.get(env.DB), m = M.get(path); if (m && Date.now() - m.t < 120e3) return m.v;
  const v = await getJson(`${DFC}/${path}`); if (v) M.set(path, { t: Date.now(), v }); return v;
}
const dIndex = env => dget(env, 'index.json');
async function dPlace(env, id) { const r = await dget(env, `${String(id).split('-')[0]}.json`); return r ? { meta: r.meta, p: (r.places || []).find(x => x.id === id) } : null; }
const DT = {
  ru: { pick: '📍 <b>Погода по районам</b>\nВыберите область, Республику Каракалпакстан или город Ташкент:', pickD: r => `📍 <b>${esc(r)}</b>\nВыберите район или город:`, search: '🔎 Поиск',
    searchAsk: '🔎 Напишите название района или города (по-русски или по-узбекски).', found: 'Найдено:', notFound: 'Ничего не найдено. Попробуйте другое написание или выберите область.',
    noData: '⚠️ Прогноз по районам сейчас недоступен: данные модели не загрузились. Попробуйте через несколько минут.', b: { a14: '📅 Прогноз на 14 дней', s48: '🕐 Прогноз на 48 часов', h72: '🕒 72 часа', d7: '📅 7 дней', d14: '📆 14 дней', mg: '📊 Метеограмма', pr: '🌧 Осадки', wd: '💨 Ветер', fg: '🌫 Туман и видимость', sn: '❄️ Снежный покров', save: '⭐ Сохранить', saved: '⭐ Сохранено ✓', daily: '🔔 Ежедневный прогноз', toPlace: '📍 К району' },
    centre: 'Прогноз для центра', model: 'модельные значения, не наблюдения', at: 'На', feels: 'ощущается', dayTo: 'Днём до', nightTo: 'ночью до', tmrDay: 'Завтра днём до',
    wind: 'Ветер', gust: 'порывы до', hum: 'Влажность', pres: 'Давление на уровне моря', mmhg: 'мм рт. ст.', cloud: 'Облачность', low: 'нижняя', prDay: 'Осадки за сегодня', none: 'нет',
    snow: 'Снежный покров', cm: 'см', mm: 'мм', ms: 'м/с', hpa: 'гПа', src: 'Модель ECMWF IFS', run: 'прогон', upd: 'обновлено', old: '⚠️ Новые данные модели задерживаются — показан последний доступный прогноз.',
    note: '<i>Материал подготовлен Osmon на основе численных метеорологических моделей. За достоверной информацией обращайтесь в Узгидромет.</i>',
    favHead: '⭐ <b>Мои места</b>', favNone: 'Сохранённых мест пока нет. Откройте «📍 Погода по районам», выберите район и нажмите «⭐ Сохранить».', favMain: '✅ основное', makeMain: 'Сделать основным', del: '✖',
    favNote: 'Основное место используется для /today, /tomorrow и ежедневного прогноза.', dailyFor: n => `Ежедневный прогноз придёт для: <b>${esc(n)}</b> (основное место).`,
    tmr: 'Погода на завтра', periods: { night: 'Ночь', morning: 'Утро', day: 'День', evening: 'Вечер' }, chooseFirst: 'Сначала выберите место: «📍 Погода по районам» → район → «⭐ Сохранить».',
    pr: { head: '🌧 <b>Осадки</b>', h72: 'Ближайшие 72 часа:', d7: 'По дням (7 дней):', rain: 'дождь', snow: 'снег', mix: 'дождь со снегом', no: 'без осадков', max3: 'макс. за 3 ч' },
    wd: { head: '💨 <b>Ветер</b>', note: 'Сильный ветер — от 15 м/с (оценка модели, не штормовое предупреждение).' },
    fg: { head: '🌫 <b>Туман и видимость</b> · расчётная оценка', none: 'По модели риска тумана в ближайшие 72 часа нет.', how: 'Видимость оценена по температуре, точке росы, ветру и нижней облачности (метод FSL); модель IFS видимость не выдаёт. Это не наблюдения.', lv: ['высокий (< 200 м)', 'повышенный (< 500 м)', 'умеренный (< 1 км)'] },
    sn: { head: '❄️ <b>Снежный покров</b>', now: 'Сейчас (модель)', fall: 'Снегопад по дням (водный эквивалент)', no: 'Снежного покрова нет и снегопада не ожидается.', depth: 'высота' } },
  uz: { pick: '📍 <b>Tumanlar bo‘yicha ob-havo</b>\nViloyatni, Qoraqalpog‘iston Respublikasini yoki Toshkent shahrini tanlang:', pickD: r => `📍 <b>${esc(r)}</b>\nTuman yoki shaharni tanlang:`, search: '🔎 Qidirish',
    searchAsk: '🔎 Tuman yoki shahar nomini yozing (o‘zbekcha yoki ruscha).', found: 'Topildi:', notFound: 'Hech narsa topilmadi. Boshqacha yozib ko‘ring yoki viloyatni tanlang.',
    noData: '⚠️ Tumanlar bo‘yicha prognoz hozir mavjud emas: model ma’lumotlari yuklanmadi. Bir necha daqiqadan so‘ng urinib ko‘ring.', b: { a14: '📅 14 kunlik prognoz', s48: '🕐 48 soatlik prognoz', h72: '🕒 72 soat', d7: '📅 7 kun', d14: '📆 14 kun', mg: '📊 Meteogramma', pr: '🌧 Yog‘in', wd: '💨 Shamol', fg: '🌫 Tuman va ko‘rinish', sn: '❄️ Qor qoplami', save: '⭐ Saqlash', saved: '⭐ Saqlandi ✓', daily: '🔔 Kundalik prognoz', toPlace: '📍 Tumanga' },
    centre: 'Prognoz markaz uchun', model: 'model qiymatlari, kuzatuv emas', at: 'Soat', feels: 'his qilinadi', dayTo: 'Kunduzi', nightTo: 'kechasi', tmrDay: 'Ertaga kunduzi',
    wind: 'Shamol', gust: 'kuchayishi', hum: 'Namlik', pres: 'Dengiz sathidagi bosim', mmhg: 'mm sim. ust.', cloud: 'Bulutlilik', low: 'past', prDay: 'Bugungi yog‘in', none: 'yo‘q',
    snow: 'Qor qoplami', cm: 'sm', mm: 'mm', ms: 'm/s', hpa: 'gPa', src: 'ECMWF IFS modeli', run: 'hisob', upd: 'yangilandi', old: '⚠️ Modelning yangi ma’lumotlari kechikmoqda — oxirgi mavjud prognoz ko‘rsatilgan.',
    note: '<i>Material Osmon tomonidan sonli meteorologik modellar asosida tayyorlangan. Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.</i>',
    favHead: '⭐ <b>Mening joylarim</b>', favNone: 'Saqlangan joylar hozircha yo‘q. «📍 Tumanlar bo‘yicha ob-havo»ni oching, tumanni tanlang va «⭐ Saqlash»ni bosing.', favMain: '✅ asosiy', makeMain: 'Asosiy qilish', del: '✖',
    favNote: 'Asosiy joy /today, /tomorrow va kundalik prognoz uchun ishlatiladi.', dailyFor: n => `Kundalik prognoz quyidagi joy uchun keladi: <b>${esc(n)}</b> (asosiy joy).`,
    tmr: 'Ertangi ob-havo', periods: { night: 'Tun', morning: 'Ertalab', day: 'Kunduz', evening: 'Kechqurun' }, chooseFirst: 'Avval joyni tanlang: «📍 Tumanlar bo‘yicha ob-havo» → tuman → «⭐ Saqlash».',
    pr: { head: '🌧 <b>Yog‘in</b>', h72: 'Yaqin 72 soat:', d7: 'Kunlar bo‘yicha (7 kun):', rain: 'yomg‘ir', snow: 'qor', mix: 'qor aralash yomg‘ir', no: 'yog‘insiz', max3: '3 soatda maks.' },
    wd: { head: '💨 <b>Shamol</b>', note: 'Kuchli shamol — 15 m/s dan (model bahosi, bo‘ron ogohlantirishi emas).' },
    fg: { head: '🌫 <b>Tuman va ko‘rinish</b> · hisob-kitob bahosi', none: 'Model bo‘yicha yaqin 72 soatda tuman xavfi yo‘q.', how: 'Ko‘rinish harorat, shudring nuqtasi, shamol va past bulutlilik bo‘yicha baholangan (FSL usuli); IFS modeli ko‘rinishni bermaydi. Bu kuzatuv emas.', lv: ['yuqori (< 200 m)', 'oshgan (< 500 m)', 'o‘rtacha (< 1 km)'] },
    sn: { head: '❄️ <b>Qor qoplami</b>', now: 'Hozir (model)', fall: 'Kunlar bo‘yicha qor yog‘ishi (suv ekvivalenti)', no: 'Qor qoplami yo‘q va qor yog‘ishi kutilmaydi.', depth: 'balandligi' } },
};
const DIRS = { ru: ['северный', 'северо-восточный', 'восточный', 'юго-восточный', 'южный', 'юго-западный', 'западный', 'северо-западный'], uz: ['shimoliy', 'shimoli-sharqiy', 'sharqiy', 'janubi-sharqiy', 'janubiy', 'janubi-g‘arbiy', 'g‘arbiy', 'shimoli-g‘arbiy'] };
const WDN = { ru: ['воскресенье', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота'], uz: ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'] };
const dg = t => { const r = Math.round(t); return r === 0 ? '0°' : r > 0 ? `+${r}°` : `−${-r}°`; };
const n1 = x => String(Math.round(x * 10) / 10).replace('.', ',');
const locMs = s => Date.parse(s + ':00Z') - TZ * 3600e3;          // a local «YYYY-MM-DDTHH:MM» of the series → UTC ms
const ldate = (ms, L) => { const d = new Date(ms + TZ * 3600e3); return L === 'ru' ? `${d.getUTCDate()} ${DATE.ru[d.getUTCMonth()]}` : `${d.getUTCDate()}-${DATE.uz[d.getUTCMonth()]}`; };
const lhm = ms => { const d = new Date(ms + TZ * 3600e3), z = n => String(n).padStart(2, '0'); return `${z(d.getUTCHours())}:${z(d.getUTCMinutes())}`; };
function vis(T, Td, W, LC) {   // FSL visibility estimate (m) — the same method as the fog product
  const es = x => 6.112 * Math.exp(17.62 * x / (243.12 + x)), RH = Math.min(100, Math.max(1, 100 * es(Td) / es(T)));
  let v = 1609 * 6000 * (T - Td) / Math.pow(RH, 1.75); if (W > 3) v *= 1 + (W - 3); v = Math.min(20000, Math.max(30, v));
  if (LC >= 80 && RH >= 95 && W <= 2) v = Math.min(v, 900); return v;
}
function skyKind(C, P, S, pt, hours, v, T) {
  if (P >= 0.3) { if (pt === 3 || pt === 12) return 'frz'; if (pt === 8) return 'hail'; if (S >= 0.7 * P) return 'snow'; if (S >= 0.2 * P || pt === 6 || pt === 7) return 'sleet'; return P / hours < 0.08 && C >= 80 ? 'drizzle' : 'rain'; }
  if (v != null && v < 1000) return T < 0 ? 'ffog' : 'fog'; if (v != null && v < 5000) return 'haze';
  return C < 15 ? 'clear' : C < 40 ? 'few' : C < 70 ? 'partly' : C < 90 ? 'cloudy' : 'overcast';
}
const SKYN = { ru: { clear: '☀️ Ясно', few: '🌤 Малооблачно', partly: '⛅ Переменная облачность', cloudy: '☁️ Облачно', overcast: '☁️ Пасмурно', rain: '🌧 Дождь', drizzle: '🌦 Морось', snow: '🌨 Снег', sleet: '🌨 Мокрый снег', frz: '🧊 Ледяной дождь', hail: '🌨 Ледяная крупа', fog: '🌫 Туман (расчётный)', ffog: '🌫 Замерзающий туман (расчётный)', haze: '🌫 Дымка (расчётная)' },
  uz: { clear: '☀️ Ochiq havo', few: '🌤 Kam bulutli', partly: '⛅ Qisman bulutli', cloudy: '☁️ Bulutli', overcast: '☁️ Bulutli', rain: '🌧 Yomg‘ir', drizzle: '🌦 Mayda yomg‘ir', snow: '🌨 Qor', sleet: '🌨 Qor aralash yomg‘ir', frz: '🧊 Muzli yomg‘ir', hail: '🌨 Do‘l', fog: '🌫 Tuman (hisobiy)', ffog: '🌫 Muzlovchi tuman (hisobiy)', haze: '🌫 G‘ubor (hisobiy)' } };
function feels(T, W) { const v = W * 3.6; return T <= 10 && v > 4.8 ? 13.12 + 0.6215 * T - 11.37 * Math.pow(v, 0.16) + 0.3965 * T * Math.pow(v, 0.16) : T; }
const nowIdx = S => { const t = Date.now(); let j = 0, b = 1e15; S.t.forEach((s, i) => { const d = Math.abs(locMs(s) - t); if (d < b) { b = d; j = i; } }); return j; };
function footerLine(meta, L) {
  const D = DT[L], run = Date.parse(meta.run), made = Date.parse(meta.made), res = meta.res === '0p1' ? '0,1°' : (L === 'ru' ? '0,25° (резервная сетка)' : '0,25° (zaxira to‘ri)');
  const z = n => String(n).padStart(2, '0'), r = new Date(run);
  return `<i>${D.src} ${res} · ${D.run} ${ldate(run - TZ * 3600e3 + TZ * 3600e3, L)} ${z(r.getUTCHours())} UTC · ${D.upd} ${ldate(made, L)} ${lhm(made)}</i>` + (Date.now() - made > 30 * 3600e3 ? '\n' + D.old : '');
}
export function cardText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, j = nowIdx(S), t = locMs(S.t[j]), T = S.T[j], W = S.W[j];
  const loc = new Date(Date.now() + TZ * 3600e3), today = loc.toISOString().slice(0, 10), h = loc.getUTCHours();
  const inWin = (i, a, b) => { const x = locMs(S.t[i]); return x > a && x <= b; };
  const base = Date.parse(today + 'T00:00:00Z') - TZ * 3600e3, dayStart = base + (h < 18 ? 0 : 864e5);
  const dayIx = S.t.map((_, i) => i).filter(i => inWin(i, dayStart + 9 * 3600e3, dayStart + 21 * 3600e3) && S.TX[i] != null);
  const nightIx = S.t.map((_, i) => i).filter(i => inWin(i, dayStart + 21 * 3600e3, dayStart + 33 * 3600e3) && S.TN[i] != null);
  const tx = dayIx.length ? Math.max(...dayIx.map(i => S.TX[i])) : null, tn = nightIx.length ? Math.min(...nightIx.map(i => S.TN[i])) : null;
  const pToday = S.t.reduce((a, s, i) => a + (s.slice(0, 10) === today ? S.P[i] : 0), 0), sToday = S.t.reduce((a, s, i) => a + (s.slice(0, 10) === today ? S.S[i] : 0), 0);
  const v = vis(T, S.Td[j], W, S.LC[j]), k = skyKind(S.C[j], S.P[j] || 0, S.S[j] || 0, S.pt[j], 3, v, T), dir = DIRS[L][Math.round(((S.D[j] || 0) % 360) / 45) % 8];
  const lines = [`📍 <b>${esc(P.name[L])}</b>`, `<i>${D.centre}: ${esc(P.centre[L])} (${n1(P.lat)}°, ${n1(P.lon)}°, ${P.elev} ${L === 'ru' ? 'м' : 'm'}) — ${D.model}</i>`, '',
    `🌡 ${D.at} ${lhm(t)} (${ldate(t, L)}): <b>${dg(T)}</b>, ${D.feels} ${dg(feels(T, W))}`, SKYN[L][k],
    ...(tx != null && tn != null ? [`↕️ ${h < 18 ? D.dayTo : D.tmrDay} ${dg(tx)}, ${D.nightTo} ${dg(tn)}`] : []),
    `💨 ${D.wind} ${Math.round(W)} ${D.ms}, ${dir}${S.G[j] != null ? `, ${D.gust} ${Math.round(S.G[j])} ${D.ms}` : ''}`,
    `💧 ${D.hum} ${S.RH[j]} %`, `🧭 ${D.pres}: ${Math.round(S.MSL[j])} ${D.hpa} (${Math.round(S.MSL[j] * 0.75006)} ${D.mmhg})`,
    `☁️ ${D.cloud} ${S.C[j]} % (${D.low} ${S.LC[j]} %)`,
    `🌧 ${D.prDay}: ${n1(pToday)} ${D.mm}${pToday >= 0.1 ? (sToday >= 0.7 * pToday ? ` (${DT[L].pr.snow})` : sToday >= 0.2 * pToday ? ` (${DT[L].pr.mix})` : ` (${DT[L].pr.rain})`) : ''}`,
    `❄️ ${D.snow}: ${S.SD[j] >= 1 ? `${S.SD[j]} ${D.cm}` : D.none}`, ...(admin ? ['', footerLine(meta, L), D.note] : [])];
  return lines.join('\n');
}
function cardKb(L, id, saved) {   // the approved panel under the 14-day picture (23.12.2026)
  const B = DT[L].b, c = k => b(B[k], `Dk:${L}:${id}:${k}`);
  return [[c('a14')], [c('s48'), c('mg')], [c('fg'), b(saved ? B.saved : B.save, `Ds:${L}:${id}`)], [b(B.daily, `Dd:${L}:${id}`)], nav(L, `Dr:${L}:${id.split('-')[0]}`)];
}
function h72Text(P, meta, L, admin = false) {
  const S = P.series, j = nowIdx(S), out = [`🕒 <b>${esc(P.name[L])}</b> · ${L === 'ru' ? '72 часа, шаг 3 часа' : '72 soat, qadam 3 soat'}`]; let cur = '';
  for (let i = j; i < Math.min(S.t.length, j + 25); i++) {
    const t = locMs(S.t[i]), d = S.t[i].slice(0, 10);
    if (d !== cur) { cur = d; const w = new Date(t + TZ * 3600e3).getUTCDay(); out.push(`\n<b>${WDN[L][w][0].toUpperCase() + WDN[L][w].slice(1)}, ${ldate(t, L)}</b>`); }
    const k = skyKind(S.C[i], S.P[i], S.S[i], S.pt[i], 3, vis(S.T[i], S.Td[i], S.W[i], S.LC[i]), S.T[i]);
    out.push(`${lhm(t)}  ${dg(S.T[i])}  ${SKYN[L][k].split(' ')[0]} ${S.P[i] >= 0.1 ? n1(S.P[i]) + ' ' + DT[L].mm + ', ' : ''}${Math.round(S.W[i])} ${DT[L].ms}`);
  }
  return out.join('\n') + (admin ? '\n\n' + footerLine(meta, L) : '');
}
function prText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, j = nowIdx(S), by = {};
  for (let i = j + 1; i < Math.min(S.t.length, j + 25); i++) { const d = S.t[i].slice(0, 10); const o = by[d] || (by[d] = { p: 0, s: 0, mx: 0, t: locMs(S.t[i]) }); o.p += S.P[i]; o.s += S.S[i]; o.mx = Math.max(o.mx, S.P[i]); }
  const typ = (p, s) => p < 0.1 ? D.pr.no : s >= 0.7 * p ? D.pr.snow : s >= 0.2 * p ? D.pr.mix : D.pr.rain;
  const a = Object.values(by).map(o => `• ${ldate(o.t, L)}: ${n1(o.p)} ${D.mm} — ${typ(o.p, o.s)}${o.mx >= 0.1 ? ` (${D.pr.max3} ${n1(o.mx)})` : ''}`);
  const b7 = P.days.slice(0, 7).map(d => `• ${ldate(Date.parse(d.d + 'T12:00:00Z') - TZ * 3600e3, L)}: ${n1(d.p)} ${D.mm}${d.p >= 0.1 ? ' — ' + typ(d.p, d.s) : ''}`);
  return `${D.pr.head} · ${esc(P.name[L])}\n\n${D.pr.h72}\n${a.join('\n')}\n\n${D.pr.d7}\n${b7.join('\n')}${admin ? '\n\n' + footerLine(meta, L) : ''}`;
}
function wdText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, j = nowIdx(S), by = {};
  for (let i = j; i < Math.min(S.t.length, j + 25); i++) { const d = S.t[i].slice(0, 10); const o = by[d] || (by[d] = { w: 0, g: 0, dir: 0, t: locMs(S.t[i]) }); if (S.W[i] > o.w) { o.w = S.W[i]; o.dir = S.D[i]; } o.g = Math.max(o.g, S.G[i] || 0); }
  const a = Object.values(by).map(o => `• ${ldate(o.t, L)}: ${L === 'ru' ? 'до' : 'gacha'} ${Math.round(o.w)} ${D.ms}, ${DIRS[L][Math.round((o.dir % 360) / 45) % 8]}, ${D.gust} ${Math.round(o.g)} ${D.ms}${o.w >= 15 || o.g >= 20 ? ' ⚠️' : ''}`);
  return `${D.wd.head} · ${esc(P.name[L])}\n${a.join('\n')}\n\n<i>${D.wd.note}</i>${admin ? '\n\n' + footerLine(meta, L) : ''}`;
}
function fgText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, j = nowIdx(S), out = [];
  for (let i = j; i < Math.min(S.t.length, j + 25); i++) {
    if (P.elev > 2000) break; const v = vis(S.T[i], S.Td[i], S.W[i], S.LC[i]); const lv = v < 200 ? 0 : v < 500 ? 1 : v < 1000 ? 2 : -1;
    if (lv >= 0) out.push(`• ${ldate(locMs(S.t[i]), L)} ${lhm(locMs(S.t[i]))}: ${L === 'ru' ? 'риск' : 'xavf'} ${D.fg.lv[lv]}, ~${v < 1000 ? Math.round(v / 50) * 50 + ' m' : ''}`.replace(/, ~$/, ''));
  }
  return `${D.fg.head} · ${esc(P.name[L])}\n\n${out.length ? out.join('\n') : D.fg.none}\n\n<i>${D.fg.how}</i>${admin ? '\n\n' + footerLine(meta, L) : ''}`;
}
function snText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, j = nowIdx(S), dd = P.days.slice(0, 7);
  if (S.SD[j] < 1 && dd.every(d => d.s < 0.1 && d.sd < 1)) return `${D.sn.head} · ${esc(P.name[L])}\n\n${D.sn.no}${admin ? '\n\n' + footerLine(meta, L) : ''}`;
  const a = dd.map(d => `• ${ldate(Date.parse(d.d + 'T12:00:00Z') - TZ * 3600e3, L)}: ${n1(d.s)} ${D.mm} · ${D.sn.depth} ${d.sd} ${D.cm}`);
  return `${D.sn.head} · ${esc(P.name[L])}\n${D.sn.now}: ${S.SD[j]} ${D.cm}\n\n${D.sn.fall}:\n${a.join('\n')}${admin ? '\n\n' + footerLine(meta, L) : ''}`;
}
export function tomorrowText(P, meta, L, admin = false) {
  const D = DT[L], S = P.series, loc = new Date(Date.now() + TZ * 3600e3 + 864e5), d = loc.toISOString().slice(0, 10);
  const per = [['night', 0, 6], ['morning', 6, 12], ['day', 12, 18], ['evening', 18, 24]].map(([k, a, z]) => {
    const ix = S.t.map((s, i) => i).filter(i => S.t[i].slice(0, 10) === d && +S.t[i].slice(11, 13) >= a && +S.t[i].slice(11, 13) < z); if (!ix.length) return null;
    const T = ix.map(i => S.T[i]), p = ix.reduce((x, i) => x + S.P[i], 0), s = ix.reduce((x, i) => x + S.S[i], 0), C = ix.reduce((x, i) => x + S.C[i], 0) / ix.length;
    return `${D.periods[k]}: ${dg(Math.min(...T))}…${dg(Math.max(...T))}, ${SKYN[L][skyKind(C, p, s, null, 6, null, 0)].replace(/ \(.+\)/, '')}${p >= 0.1 ? `, ${n1(p)} ${D.mm}` : ''}, ${Math.round(Math.max(...ix.map(i => S.W[i])))} ${D.ms}`;
  }).filter(Boolean);
  const day = P.days.find(x => x.d === d);
  return `🌤 <b>${D.tmr} · ${esc(P.name[L])}</b>, ${ldate(Date.parse(d + 'T12:00:00Z') - TZ * 3600e3, L)}\n${day ? `↕️ ${dg(day.tmin)} … ${dg(day.tmax)}, ${n1(day.p)} ${D.mm}\n` : ''}\n${per.join('\n')}${admin ? `\n\n${footerLine(meta, L)}\n${D.note}` : ''}`;
}

// «Профессиональная метеосводка Osmon» (approved 23.12.2026): the next 48 hours as ONE text message — the brand header, the period (UTC+5), the period's
// min / max, the precipitation total, the strongest wind and gusts, the dates in bold, a compact monospaced 3-hourly list (time, icon, temperature, and
// a short note only for real precipitation or dangerous values), an analytical comment as a quote, written from the numbers only, the source line.
const ICO = { clear: ['☀️', '🌙'], few: ['🌤️', '🌙'], partly: ['⛅', '☁️'], cloudy: ['☁️', '☁️'], overcast: ['☁️', '☁️'], rain: ['🌧️', '🌧️'], drizzle: ['🌦️', '🌧️'], snow: ['🌨️', '🌨️'],
  sleet: ['🌨️', '🌨️'], frz: ['🧊', '🧊'], hail: ['🌨️', '🌨️'], fog: ['🌫️', '🌫️'], ffog: ['🌫️', '🌫️'], haze: ['🌫️', '🌫️'] };
// the words of every 3-hourly line: [day, night] — the same decision as the icon (skyKind), so the word always matches the icon
const WORD = {
  ru: { clear: ['Ясно', 'Ясная ночь'], few: ['Малооблачно', 'Малооблачно'], partly: ['Переменная облачность', 'Облачно с прояснениями'], cloudy: ['Облачно', 'Облачно'],
    overcast: ['Пасмурно', 'Пасмурно'], rain: ['Дождь', 'Дождь'], drizzle: ['Морось', 'Морось'], snow: ['Снег', 'Снег'], sleet: ['Мокрый снег', 'Мокрый снег'],
    frz: ['Ледяной дождь', 'Ледяной дождь'], hail: ['Ледяная крупа', 'Ледяная крупа'], fog: ['Туман', 'Туман'], ffog: ['Замерзающий туман', 'Замерзающий туман'], haze: ['Дымка', 'Дымка'] },
  uz: { clear: ['Ochiq havo', 'Ochiq osmon'], few: ['Kam bulutli', 'Kam bulutli'], partly: ['Qisman bulutli', 'Qisman bulutli'], cloudy: ['Bulutli', 'Bulutli'],
    overcast: ['Bulutli', 'Bulutli'], rain: ['Yomg‘ir', 'Yomg‘ir'], drizzle: ['Mayda yomg‘ir', 'Mayda yomg‘ir'], snow: ['Qor', 'Qor'], sleet: ['Qor aralash yomg‘ir', 'Qor aralash yomg‘ir'],
    frz: ['Muzli yomg‘ir', 'Muzli yomg‘ir'], hail: ['Do‘l', 'Do‘l'], fog: ['Tuman', 'Tuman'], ffog: ['Muzlovchi tuman', 'Muzlovchi tuman'], haze: ['G‘ubor', 'G‘ubor'] },
};
const S48 = {
  ru: { t: 'Прогноз на 48 часов', range: 'Температура', pr: 'Осадки', wind: 'Ветер', gust: 'порывы', ms: 'м/с', mm: 'мм', zero: 'без осадков', src: 'Источник: ECMWF Open Data · модель ECMWF IFS',
    run: 'прогон', upd: 'обновлено', res2: '0,25° (резервная сетка)', note: 'Материал подготовлен Osmon на основе численных метеорологических моделей. За достоверной информацией обращайтесь в Узгидромет.',
    c: { warm: d => `Потепление: дневной максимум растёт с ${d[0]} до ${d[1]}.`, cool: d => `Похолодание: дневной максимум снижается с ${d[0]} до ${d[1]}.`, steady: 'Температура без больших изменений.',
      frost: t => `Ночью мороз до ${t}.`, dry: 'Осадков не ожидается.', wet: (x, k) => `Осадки ${x} мм — ${k}.`, kinds: { rain: 'дождь', snow: 'снег', mix: 'дождь со снегом' },
      windS: (w, g) => `Сильный ветер до ${w} м/с${g ? `, порывы до ${g} м/с` : ''}.`, windL: 'Ветер слабый.', fog: n => `Возможен туман (расчётная оценка) — ${n}.`, ice: 'Возможен гололёд: осадки при отрицательной температуре.' },
    b7: '📅 Прогноз на 14 дней' },
  uz: { t: '48 soatlik prognoz', range: 'Harorat', pr: 'Yog‘in', wind: 'Shamol', gust: 'kuchayishi', ms: 'm/s', mm: 'mm', zero: 'yog‘insiz', src: 'Manba: ECMWF Open Data · ECMWF IFS modeli',
    run: 'hisob', upd: 'yangilandi', res2: '0,25° (zaxira to‘ri)', note: 'Material Osmon tomonidan sonli meteorologik modellar asosida tayyorlangan. Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.',
    c: { warm: d => `Iliqlashish: kunduzgi maksimum ${d[0]} dan ${d[1]} gacha ko‘tariladi.`, cool: d => `Sovish: kunduzgi maksimum ${d[0]} dan ${d[1]} gacha pasayadi.`, steady: 'Harorat katta o‘zgarishsiz.',
      frost: t => `Kechasi ${t} gacha sovuq.`, dry: 'Yog‘in kutilmaydi.', wet: (x, k) => `Yog‘in ${x} mm — ${k}.`, kinds: { rain: 'yomg‘ir', snow: 'qor', mix: 'qor aralash yomg‘ir' },
      windS: (w, g) => `Kuchli shamol ${w} m/s gacha${g ? `, kuchayishi ${g} m/s gacha` : ''}.`, windL: 'Shamol kuchsiz.', fog: n => `Tuman ehtimoli bor (hisobiy baho) — ${n}.`, ice: 'Muzlash ehtimoli: manfiy haroratda yog‘in.' },
    b7: '📅 14 kunlik prognoz' },
};
export function summary48(P, meta, L, admin = false, region = '') {
  const X = S48[L], S = P.series, j = nowIdx(S), ix = []; for (let i = j; i < S.t.length && i <= j + 16; i++) ix.push(i);
  const T = ix.map(i => S.T[i]), lo = Math.min(...T), hi = Math.max(...T), pr = ix.slice(1).reduce((a, i) => a + S.P[i], 0), sn = ix.slice(1).reduce((a, i) => a + S.S[i], 0);
  const wmax = Math.max(...ix.map(i => S.W[i])), gmax = Math.max(...ix.map(i => S.G[i] || 0)), t0 = locMs(S.t[ix[0]]), t1 = locMs(S.t[ix[ix.length - 1]]);
  const pad = v => dg(v).padStart(4, ' '), out = [`<b>OSMON · ${esc(P.name[L])}${region ? ', ' + esc(region) : ''}</b>`, `<b>${X.t}</b>`, `${ldate(t0, L)} ${lhm(t0)} — ${ldate(t1, L)} ${lhm(t1)} (UTC+5)`, '',
    `🌡 ${X.range}: ${dg(lo)} … ${dg(hi)}`, `🌧 ${X.pr}: ${pr >= 0.1 ? `${n1(pr)} ${X.mm}` : X.zero}`, `💨 ${X.wind}: ${L === 'ru' ? 'до' : ''} ${Math.round(wmax)} ${X.ms}${gmax ? `, ${X.gust} ${Math.round(gmax)} ${X.ms}` : ''}`.replace('  ', ' ')];
  let cur = '', fogN = 0, ice = false;
  for (const i of ix) {
    const t = locMs(S.t[i]), d = S.t[i].slice(0, 10), hr = +S.t[i].slice(11, 13), night = hr >= 18 || hr < 6;
    if (d !== cur) { cur = d; const w = new Date(t + TZ * 3600e3).getUTCDay(); out.push('', `<b>${WDN[L][w][0].toUpperCase() + WDN[L][w].slice(1)}, ${ldate(t, L)}</b>`); }
    const v = vis(S.T[i], S.Td[i], S.W[i], S.LC[i]), k = skyKind(S.C[i], S.P[i], S.S[i], S.pt[i], 3, P.elev > 2000 ? null : v, S.T[i]);
    if (v < 1000 && P.elev <= 2000) fogN++; if (S.P[i] >= 0.3 && S.T[i] <= 0 && S.S[i] < 0.7 * S.P[i]) ice = true;
    const strong = S.W[i] >= 12 || (S.G[i] || 0) >= 17, lowv = P.elev <= 2000 && v < 5000;
    const extra = [S.P[i] >= 0.1 ? `${n1(S.P[i])} ${X.mm}` : '',
      strong ? `${X.wind.toLowerCase()} ${Math.round(S.W[i])} ${X.ms}${S.G[i] ? `, ${X.gust} ${Math.round(S.G[i])}` : ''}` : '',
      lowv ? `${L === 'ru' ? 'видимость' : 'ko‘rinish'} ~${v < 1000 ? Math.round(v / 50) * 50 + (L === 'ru' ? ' м' : ' m') : n1(v / 1000) + (L === 'ru' ? ' км' : ' km')}` : ''].filter(Boolean).join(' · ');
    const tC = `${dg(S.T[i])}C`.padStart(5, ' ');
    out.push(`<code>${lhm(t)} · ${tC}</code> ${ICO[k][night ? 1 : 0]} ${WORD[L][k][night ? 1 : 0]}${extra ? ' · ' + extra : ''}`);
  }
  // the comment: from the numbers above only
  const C = X.c, days = {}; for (const i of ix) { const d = S.t[i].slice(0, 10); (days[d] = days[d] || []).push(S.T[i]); }
  const dmax = Object.values(days).filter(a => a.length >= 4).map(a => Math.max(...a)), com = [];
  if (dmax.length >= 2) { const dd = dmax[dmax.length - 1] - dmax[0]; com.push(dd >= 3 ? C.warm([dg(dmax[0]), dg(dmax[dmax.length - 1])]) : dd <= -3 ? C.cool([dg(dmax[0]), dg(dmax[dmax.length - 1])]) : C.steady); }
  if (lo < 0) com.push(C.frost(dg(lo)));
  com.push(pr < 0.1 ? C.dry : C.wet(n1(pr), sn >= 0.7 * pr ? C.kinds.snow : sn >= 0.2 * pr ? C.kinds.mix : C.kinds.rain));
  if (ice) com.push(C.ice);
  com.push(wmax >= 15 || gmax >= 20 ? C.windS(Math.round(wmax), Math.round(gmax)) : wmax < 5 ? C.windL : '');
  if (fogN) com.push(C.fog(L === 'ru' ? `${fogN * 3} ч из 48` : `48 soatdan ${fogN * 3} soat`));
  const run = new Date(Date.parse(meta.run)), z = n => String(n).padStart(2, '0'), made = Date.parse(meta.made);
  out.push('', `<blockquote>${com.filter(Boolean).join(' ')}</blockquote>`,
    `<i>${X.note}</i>`, '📣 @osmon_obhavo');
  return out.join('\n');
}

async function favs(env, chat) { return (await qa(env, 'SELECT pid, main FROM favs WHERE chat_id = ?1 ORDER BY main DESC, added', chat)) || []; }
async function mainPlace(env, chat) { const f = await favs(env, chat); return f.length ? (f.find(x => x.main === 1) || f[0]).pid : null; }
async function placeName(env, id, L) { const I = await dIndex(env); for (const r of (I && I.regions) || []) for (const p of r.places) if (p.id === id) return p[L]; return id; }
export async function districtView(env, chat, L, k, p, mid, isMedia) {
  const D = DT[L], X = T[L], go = m => show(env, chat, L, m, isMedia ? 0 : mid), err = () => go({ text: D.noData, kb: [nav(L, `h:${L}`)] });
  if (k === 'D') { const I = await dIndex(env); if (!I) return err(); const rows = []; const R = REGION_ORDER.map(id => I.regions.find(r => r.id === id)).filter(r => r && r.places.length);
    for (let i = 0; i < R.length; i += 2) rows.push(R.slice(i, i + 2).map(r => b(r[L], `Dr:${L}:${r.id}`)));
    return go({ text: D.pick, kb: [...rows, [b(D.search, `Dq:${L}`)], nav(L, `h:${L}`)] }); }
  if (k === 'Dq') { await qr(env, 'UPDATE users SET mode = ?2 WHERE chat_id = ?1', chat, 'search:' + L); return go({ text: D.searchAsk, kb: [nav(L, `D:${L}`)] }); }
  if (k === 'Dr') { const I = await dIndex(env); if (!I) return err(); const r = I.regions.find(x => x.id === p[2]); if (!r) return districtView(env, chat, L, 'D', p, mid, isMedia);
    const ps = placesOrdered(r, L), rows = []; for (let i = 0; i < ps.length; i += 2) rows.push(ps.slice(i, i + 2).map(x => b(x[L], `Dp:${L}:${x.id}`)));
    return go({ text: D.pickD(r[L]), kb: [...rows, nav(L, `D:${L}`)] }); }
  const id = p[2], got = await dPlace(env, id); if (!got || !got.p) return err(); const P = got.p, meta = got.meta;
  await qr(env, 'INSERT INTO uses (day, k, n) VALUES (?1, ?2, 1) ON CONFLICT(day, k) DO UPDATE SET n = n + 1', tday(Date.now()), 'district:' + id);
  const saved = !!(await q1(env, 'SELECT 1 AS x FROM favs WHERE chat_id = ?1 AND pid = ?2', chat, id)), adm = await isAdmin(env, { id: chat });
  const ver = String(Date.parse(meta.made) / 1000 | 0), img = kk => `${DFC}/img/${id}_${kk}_${L}.jpg`;
  const photo = async (kk, kb) => { tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' }); const url = img(kk), key = `fid:${url}:${ver}`, fid = await kv(env, key);
    const body = { chat_id: chat, reply_markup: { inline_keyboard: kb } };
    let r = await tg(env, 'sendPhoto', { ...body, photo: fid || `${url}?v=${ver}` });
    if (!r.ok && fid) r = await tg(env, 'sendPhoto', { ...body, photo: `${url}?v=${ver}` });
    if (r.ok && r.result.photo) await kv(env, key, r.result.photo.slice(-1)[0].file_id); else if (!r.ok) await tg(env, 'sendMessage', { chat_id: chat, text: D.noData, reply_markup: { inline_keyboard: kb } }); return r; };
  if (k === 'Dp') return photo('a14', cardKb(L, id, saved));   // the place: the 14 days in Arctic Blue at once (approved 23.12.2026)
  if (k === 'Ds') { if (saved) await qr(env, 'DELETE FROM favs WHERE chat_id = ?1 AND pid = ?2', chat, id);
    else { const n = (await favs(env, chat)).length; await qr(env, 'INSERT OR IGNORE INTO favs (chat_id, pid, main, added) VALUES (?1, ?2, ?3, ?4)', chat, id, n ? 0 : 1, iso()); }
    const r = await tg(env, 'editMessageReplyMarkup', { chat_id: chat, message_id: mid, reply_markup: { inline_keyboard: cardKb(L, id, !saved) } });   // only the button changes
    return r.ok ? r : photo('a14', cardKb(L, id, !saved)); }
  if (k === 'Dd') { if (!saved) await qr(env, 'INSERT OR IGNORE INTO favs (chat_id, pid, main, added) VALUES (?1, ?2, 0, ?3)', chat, id, iso());
    await qr(env, 'UPDATE favs SET main = CASE WHEN pid = ?2 THEN 1 ELSE 0 END WHERE chat_id = ?1', chat, id);
    const Pr = await getPrefs(env, chat); const m = notifMenu(L, 'daily', Pr); m.text = `${D.dailyFor(P.name[L])}\n\n${m.text}`; m.kb[m.kb.length - 1] = nav(L, `Dp:${L}:${id}`); return go(m); }
  if (k === 'Dk') {
    const kind = p[3], back = [[b(D.b.toPlace, `Dp:${L}:${id}`), b(X.home, `h:${L}`)]];
    const txt = t => tg(env, 'sendMessage', { chat_id: chat, text: t, parse_mode: 'HTML', disable_web_page_preview: true, reply_markup: { inline_keyboard: back } });
    if (kind === 'mg') return photo('mg', back);
    if (kind === 's48') return tg(env, 'sendMessage', { chat_id: chat, text: summary48(P, meta, L, adm, ((((await dIndex(env)) || {}).regions || []).find(r => r.id === id.split('-')[0]) || {})[L]), parse_mode: 'HTML', disable_web_page_preview: true,
      reply_markup: { inline_keyboard: [[b(D.b.a14, `Dk:${L}:${id}:a14`)], [b(X.back, `Dp:${L}:${id}`), b(X.home, `h:${L}`)]] } });
    if (kind === 'fg') return txt(fgText(P, meta, L, adm));
    return photo('a14', cardKb(L, id, saved));   // a14, and the buttons of earlier messages (72 h, 7 days, precipitation, wind, snow): the 14 days
  }
  return photo('a14', cardKb(L, id, saved));
}
export async function favView(env, chat, L, k, p, mid, isMedia) {
  const D = DT[L], go = m => show(env, chat, L, m, isMedia ? 0 : mid);
  if (k === 'Fm') await qr(env, 'UPDATE favs SET main = CASE WHEN pid = ?2 THEN 1 ELSE 0 END WHERE chat_id = ?1', chat, p[2]);
  if (k === 'Fx') { await qr(env, 'DELETE FROM favs WHERE chat_id = ?1 AND pid = ?2', chat, p[2]); const f = await favs(env, chat); if (f.length && !f.some(x => x.main === 1)) await qr(env, 'UPDATE favs SET main = 1 WHERE chat_id = ?1 AND pid = ?2', chat, f[0].pid); }
  const f = await favs(env, chat); if (!f.length) return go({ text: `${D.favHead}\n${D.favNone}`, kb: [[b(T[L].m.districts, `D:${L}`)], nav(L, `h:${L}`)] });
  const rows = []; for (const x of f) { const n = await placeName(env, x.pid, L); rows.push([b(`${x.main ? '✅ ' : '📍 '}${n}`, `Dp:${L}:${x.pid}`), ...(x.main ? [] : [b('✅', `Fm:${L}:${x.pid}`)]), b(D.del, `Fx:${L}:${x.pid}`)]); }
  return go({ text: `${D.favHead}\n${D.favNote}`, kb: [...rows, [b(T[L].m.districts, `D:${L}`), b(NT[L].daily, `Nd:${L}`)], nav(L, `h:${L}`)] });
}
const fold = s => String(s || '').toLowerCase().replace(/[ʻ'`’‘]/g, '‘').replace(/ё/g, 'е').replace(/\s+(район|tumani|shahri|г\.)/g, '').trim();
export async function searchPlaces(env, q) {
  const I = await dIndex(env); if (!I) return null; const f = fold(q); if (f.length < 2) return [];
  const out = []; for (const r of I.regions) for (const p of r.places) if (fold(p.ru).includes(f) || fold(p.uz).includes(f)) out.push({ ...p, region: r });
  await qr(env, 'INSERT INTO searches (day, q, found, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, q) DO UPDATE SET n = n + 1', tday(Date.now()), q.slice(0, 60), out.length ? 1 : 0);
  return out.slice(0, 12);
}

/* ---------- the database backup (owner only): every table → gzip JSON Lines to the owner, checked before sending ---------- */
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
export async function sendBackup(env, chat, auto = false) {
  const stamp = new Date().toISOString().slice(0, 16).replace('T', '_').replace(':', '-'); let sent = 0, fail = '';
  const B = await makeBackup(env, async (f, k, p) => {
    const fd = new FormData(); fd.append('chat_id', String(chat)); fd.append('caption', `💾 Часть ${k} · ${(p.size / 1e6).toFixed(1)} МБ`);
    fd.append('document', new Blob([f], { type: 'application/gzip' }), `osmon_db_${stamp}_part${k}.jsonl.gz`);
    const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendDocument`, { method: 'POST', body: fd }).then(x => x.json()).catch(e => ({ ok: false, description: String(e) }));
    if (r.ok) sent++; else fail = r.description || 'Telegram не принял файл';
  });
  const lines = Object.entries(B.counts).map(([n, c]) => `${c.check === c.db ? '✓' : '✗'} ${n}: ${c.db}`);
  const all = sent === B.parts.length;
  await tg(env, 'sendMessage', { chat_id: chat, text: `💾 <b>Резервная копия базы osmon</b> · ${tash(B.made)} (UTC+5)${auto ? ' · автоматическая' : ''}\nФайлов: ${sent} из ${B.parts.length}${fail ? ` (ошибка: ${esc(fail)})` : ''} · ${(B.parts.reduce((a, x) => a + x, 0) / 1e6).toFixed(1)} МБ\nПроверка восстановления: ${B.ok ? '✓ файлы открыты, все строки на месте' : '✗ расхождение'}\n\n${lines.join('\n')}`.slice(0, 4000), parse_mode: 'HTML' });
  if (all) await kv(env, 'backup_last', JSON.stringify({ made: B.made, ok: B.ok, parts: B.parts, counts: B.counts }));
  return { sent: all, ok: B.ok, size: B.parts.reduce((a, x) => a + x, 0), tables: lines.length, error: fail };
}

export const isOwner = isAdmin;
// the automatic copy (the owner, 23.12.2026: «резервную кнопку автоматизировать»): every day at 04:00 Tashkent (the quietest hour) the copy is queued
// for the owner once; the next tick makes and sends it (the same files and the same restore check as the button)
export const AUTO_BACKUP_HOUR = 4;
export async function autoBackup(env, now = Date.now()) {
  if (env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN) return 'github';   // 25.12.2026: the nightly copy is GitHub's backup.yml (04:00 Tashkent); the in-bot copy could not finish 178 MB within Cloudflare's limits
  const t = new Date(now + TZ * 3600e3), day = tday(now); if (t.getUTCHours() < AUTO_BACKUP_HOUR) return 'not yet';
  if ((await kv(env, 'backup_auto_day')) === day) return 'done today';
  const owner = (await adminIds(env))[0]; if (!owner) return 'no owner';
  if (!(await kv(env, 'backup_req'))) await kv(env, 'backup_req', JSON.stringify({ chat: Number(owner), at: iso(now), auto: true }));
  await kv(env, 'backup_auto_day', day); return 'queued';
}
export async function backupTick(env) {   // a queued /backup: taken once (cleared first, so a failure never loops), then made and sent
  const q = JSON.parse((await kv(env, 'backup_req')) || 'null'); if (!q) return 'none';
  await qr(env, "DELETE FROM meta WHERE k = 'backup_req'"); if ((env.GH_DISPATCH || env.GH_TOKEN || env.GITHUB_TOKEN) && (await ghDispatch(env, 'backup.yml', {}))) return 'github';   // an old queued request → the GitHub copy
  const r = await sendBackup(env, q.chat, !!q.auto);
  if (!r.sent) await tg(env, 'sendMessage', { chat_id: q.chat, text: `⚠️ Копия не отправлена: ${r.error || 'Telegram не принял файл'}` }); return r;
}

/* ---------- one callback router ---------- */
export function answerFor(cb) {
  const p = (cb.data || '').split(':'); return { method: 'answerCallbackQuery', callback_query_id: cb.id, ...(p[0] === 'L' && LANGS.includes(p[1]) ? { text: T[p[1]].langSet } : {}) };
}
const FREE = ['L', 'g', 'c', 'I', 'S', 'AC', 'A', 'X'];   // screens that do not need the channel check
async function mainFor(env, chat, L, from) { return menu(L, 'main', null, null, { name: from && from.first_name, admin: await isAdmin(env, from) }); }
async function pending(env, chat) { const r = await q1(env, 'SELECT mode FROM users WHERE chat_id = ?1', chat); return r && /^pend:sub_/.test(r.mode || '') ? r.mode.slice(9) : r && /^pend:f_/.test(r.mode || '') ? r.mode.slice(5) : null; }
const DEEP_FILM = /^f_(uz|world|europe|asia|eurasia)_(temp|precip|cloud|wind|fog)_(48h|72h|7d|14d)$/;
async function afterAccess(env, chat, L, from, edit, note) {   // the channel is confirmed: the category from a channel link (kept through the language and the check), or the main menu
  const c = await pending(env, chat);
  if (c && ALLCATS.includes(c)) { await qr(env, 'UPDATE users SET mode = NULL WHERE chat_id = ?1', chat); return deepAsk(env, chat, L, c, edit, note); }
  const f = c && c.match(DEEP_FILM);   // a post's button: that very forecast, in the user's language
  if (f) { await qr(env, 'UPDATE users SET mode = NULL WHERE chat_id = ?1', chat); return sendFilm(env, chat, L, f[1], f[2], f[1] === 'uz' ? f[3] : '7d'); }
  const m = await mainFor(env, chat, L, from); if (note) m.text = note + '\n\n' + m.text; return show(env, chat, L, m, edit);
}
async function deepAsk(env, chat, L, c, edit, note) {
  const P = await getPrefs(env, chat), N = NT[L], name = CL[L][c];
  const m = on(P, c) ? { text: N.already(name), kb: [[b(N.setup, `N:${L}`)], [b(T[L].home, `h:${L}`)]] }
    : { text: N.deep(name), kb: [[b(N.yes, `Y:${L}:${c}`)], [b(N.allN, `N:${L}`), b(T[L].home, `h:${L}`)]] };
  if (note) m.text = note + '\n\n' + m.text; return show(env, chat, L, m, edit);
}
export async function onCallback(env, cb, answered = false) {
  const chat = cb.message.chat.id, mid = cb.message.message_id, p = (cb.data || '').split(':'), k = p[0];
  if (!answered) { const { method, ...a } = answerFor(cb); tg(env, method, a); }
  try {
    await touch(env, chat, cb.from, k.length <= 3 ? k : null);
    if (k === 'A' || k === 'AC') {   // the admin: checked on every tap
      if (!(await isAdmin(env, cb.from))) return tg(env, 'sendMessage', { chat_id: chat, text: '⛔ Этот раздел доступен только администратору.' });
      return k === 'AC' ? doConfirmed(env, chat, mid, p[1]) : adminView(env, p[1] || 'home', chat, cb.message.video || cb.message.photo || cb.message.document ? 0 : mid, p.slice(2).join(':'));
    }
    if (k === 'L' && LANGS.includes(p[1])) {
      await setLang(env, chat, p[1]); userCommands(env, chat, p[1], cb.from).catch(() => {});
      const a = await access(env, chat, cb.from);
      if (a === 'ok') return afterAccess(env, chat, p[1], cb.from, cb.message.photo ? 0 : mid);
      return show(env, chat, p[1], menu(p[1], 'gate', null, null, { note: `${T[p[1]].langSet}${a === 'err' ? '\n' + T[p[1]].gateErr : ''}` }), cb.message.photo ? 0 : mid);
    }
    const L = LANGS.includes(p[1]) ? p[1] : await getLang(env, chat, cb.from);
    if (!L) return show(env, chat, 'ru', menu('ru', 'lang'), mid);
    const X = T[L], terr = TERR.includes(p[2]) ? p[2] : 'uz';
    const isMedia = !!(cb.message.video || cb.message.photo || cb.message.document);
    const go = m => show(env, chat, L, m, isMedia ? 0 : mid);
    if (k === 'c') { const a = await access(env, chat, cb.from, true);
      if (a === 'ok') return afterAccess(env, chat, L, cb.from, isMedia ? 0 : mid, X.thanks);
      return go(menu(L, 'gate', null, null, { note: a === 'err' ? X.gateErr : X.gateNo })); }
    if (k === 'g') return go(menu(L, 'lang'));
    if (k === 'I') return go(menu(L, 'about'));
    if (k === 'S') return go(menu(L, 'settings'));
    if (!FREE.includes(k)) { const a = await access(env, chat, cb.from);
      if (a !== 'ok') return go(menu(L, 'gate', null, null, { note: a === 'paused' ? X.paused : a === 'err' ? X.gateErr : '' })); }
    if (k === 'h') return go(await mainFor(env, chat, L, cb.from));
    if (k === 't') return go(menu(L, 'terr', terr));
    if (k === 'l' && (LAYERS.includes(p[3]) || (terr === 'uz' && ULAYERS.includes(p[3])))) return go(menu(L, 'layer', terr, p[3]));
    if (k === 'Tn') {   // the latest temperature map (all its information is on the picture: no caption, no technical message)
      // ONE map (the owner, 24.12.2026): the model field as the colour, the stations' observed temperatures as the numbers; while no
      // observation map of the last 4 hours exists, the model map
      const O = await getJson(FILES.factMeta()); tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_photo' });
      if (O && Date.now() - Date.parse(O.valid) < 13 * 3600e3) return media(env, chat, L, 'photo', FILES.factNow(L), '', `t:${L}:uz`, `${O.valid}_${O.made}`);
      const M = await getJson(FILES.tempMeta());
      return media(env, chat, L, 'photo', FILES.tempNow(L), '', `t:${L}:uz`, M ? `${M.run}_${M.valid}` : undefined);
    }
    if (k === 'w') return go(menu(L, 'week', terr));
    if (k === 'W' && ['world', 'europe', 'asia', 'eurasia'].includes(terr) && WLAYERS.includes(p[3])) return sendFilm(env, chat, L, terr, p[3], '7d');
    if (k === 'v' && terr === 'uz' && ULAYERS.includes(p[3]) && PERIODS.includes(p[4])) {   // the Osmon films: the last correct set and its run
      return sendFilm(env, chat, L, 'uz', p[3], p[4]);
    }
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
    if (k === 'n' || k === 's') return todayReply(env, chat, L);
    if (['D', 'Dq', 'Dr', 'Dp', 'Dk', 'Ds', 'Dd'].includes(k)) return districtView(env, chat, L, k, p, mid, isMedia);
    if (['F', 'Fm', 'Fx'].includes(k)) return favView(env, chat, L, k, p, mid, isMedia);
    // notifications: every tap saves at once and redraws the same message
    if (k[0] === 'N' || k === 'Y') {
      const P = await getPrefs(env, chat);
      if (k === 'Y' && ALLCATS.includes(p[2])) { if (!on(P, p[2])) P.cats.push(p[2]); await savePrefs(env, chat, P);
        return go({ text: NT[L].done(CL[L][p[2]]), kb: [[b(NT[L].setup, `N:${L}`)], [b(X.home, `h:${L}`)]] }); }
      if (k === 'Nt' && ALLCATS.includes(p[2])) { P.cats = on(P, p[2]) ? P.cats.filter(c => c !== p[2]) : [...P.cats, p[2]]; await savePrefs(env, chat, P);
        return go(notifMenu(L, 'group', P, Object.keys(CATS).find(g => CATS[g].includes(p[2])))); }
      if (k === 'Ng' && CATS[p[2]]) return go(notifMenu(L, 'group', P, p[2]));
      if (k === 'Na') { P.cats = p[2] === '1' ? [...ALLCATS] : []; await savePrefs(env, chat, P); return go(notifMenu(L, 'home', P)); }
      if (k === 'Nr') return go(notifMenu(L, 'terr', P));
      if (k === 'Nrt' && TERRS.includes(p[2])) { P.terr = P.terr.includes(p[2]) ? P.terr.filter(t => t !== p[2]) : [...P.terr, p[2]]; await savePrefs(env, chat, P); return go(notifMenu(L, 'terr', P)); }
      if (k === 'Nm') return go(notifMenu(L, 'mine', P));
      if (k === 'Nd') return go(notifMenu(L, 'daily', P));
      if (k === 'Ndh') { P.dh = p[2] === 'off' ? null : DAILY_HOURS.includes(+p[2]) ? +p[2] : P.dh; await savePrefs(env, chat, P); return go(notifMenu(L, 'daily', P)); }
      return go(notifMenu(L, 'home', P));
    }
    // an unknown button (an old message of the earlier bot): a clear note and the current menu
    return show(env, chat, L, { ...(await mainFor(env, chat, L, cb.from)), text: X.stale + '\n\n' + X.hello(cb.from && cb.from.first_name) }, isMedia ? 0 : mid);
  } catch (e) {
    await logErr(env, `tap ${k}`, e);
    const L = LANGS.includes(p[1]) ? p[1] : 'ru'; return tg(env, 'sendMessage', { chat_id: chat, text: T[L].oops, reply_markup: { inline_keyboard: [[b(T[L].home, `h:${L}`)]] } });
  }
}
async function todayReply(env, chat, L) {
  tg(env, 'sendChatAction', { chat_id: chat, action: 'upload_video' }); const M = await shortMeta(), X = T[L];
  return media(env, chat, L, 'video', FILES.short(L), M && M.comment && M.comment[L] ? capOne(M.comment[L], L) : `<b>${X.today}</b>`, `t:${L}:uz`, M && M.made ? String(Math.floor(Date.parse(M.made) / 1000)) : undefined);
}

/* ---------- messages: /start (with a channel link's category), the user commands, the admin commands, the broadcast draft ---------- */
const ADMIN_CMD_SEC = { admin: 'home', users: 'users', dyn: 'act', searches: 'pop', accuracy: 'acc', chan: 'pub', schedule: 'sched', status: 'srv', errors: 'err', broadcast: 'bc', backup: 'bk' };
export async function onMessage(env, m) {
  const chat = m.chat.id, from = m.from || {}, text = m.text || '', cm = text.match(/^\/([a-z_]+)(?:@\w+)?(?:\s+(.*))?$/i), cmd = cm ? cm[1].toLowerCase() : '', arg = cm ? (cm[2] || '').trim() : '';
  await touch(env, chat, from, cmd ? 'cmd:' + cmd : null);
  const urow = await q1(env, 'SELECT mode, rk FROM users WHERE chat_id = ?1', chat);
  if (!urow || !urow.rk) {   // the old reply keyboard of the earlier bot goes away, once per user
    const r = await tg(env, 'sendMessage', { chat_id: chat, text: '🌤', reply_markup: { remove_keyboard: true } }); if (r.ok) tg(env, 'deleteMessage', { chat_id: chat, message_id: r.result.message_id });
    await qr(env, 'UPDATE users SET rk = 1 WHERE chat_id = ?1', chat);
  }
  const admin = await isAdmin(env, from);
  if (cmd === 'cancel') { await qr(env, 'UPDATE users SET mode = NULL WHERE chat_id = ?1', chat); const L = (await getLang(env, chat, from)) || 'ru'; return show(env, chat, L, await mainFor(env, chat, L, from), 0); }
  // the admin commands (checked on every call; to anyone else they do not exist)
  if (ADMIN_CMD_SEC[cmd] || ['changes', 'yt'].includes(cmd)) {
    if (!admin) return tg(env, 'sendMessage', { chat_id: chat, text: '⛔ Команда доступна только администратору.' });
    if (cmd === 'users' && arg === 'csv') return usersCsv(env, chat);
    if (cmd === 'changes') { const r = await gh(env, 'commits?per_page=10&sha=main'); const C = r.ok ? await r.json() : [];
      return tg(env, 'sendMessage', { chat_id: chat, parse_mode: 'HTML', disable_web_page_preview: true, text: `🆕 <b>Последние изменения</b> (main)\n\n${C.map(c => `• ${tash(c.commit.author.date)} — ${esc(c.commit.message.split('\n')[0].slice(0, 140))}`).join('\n') || 'GitHub не ответил'}` }); }
    if (cmd === 'yt') return tg(env, 'sendMessage', { chat_id: chat, text: '📺 Видеообзор для YouTube: генератор обзора был в старой сборке и удалён при сбросе 22.12.2026. Новых данных для обзора нет — команда сохранена и заработает, когда обзор будет сделан заново.' });
    return adminView(env, ADMIN_CMD_SEC[cmd], chat, 0);
  }
  if (admin && urow && urow.mode === 'bc' && !cmd) {   // the broadcast draft: a preview (the very message, copied) and the confirmation
    await qr(env, 'UPDATE users SET mode = NULL WHERE chat_id = ?1', chat); await kv(env, 'bc_draft', JSON.stringify({ chat, mid: m.message_id }));
    const a = await q1(env, 'SELECT SUM(CASE WHEN sub_ok = 1 AND COALESCE(blocked, 0) = 0 THEN 1 ELSE 0 END) AS s, SUM(CASE WHEN COALESCE(blocked, 0) = 0 THEN 1 ELSE 0 END) AS n FROM users') || {};
    await tg(env, 'copyMessage', { chat_id: chat, from_chat_id: chat, message_id: m.message_id });
    const t1 = [...crypto.getRandomValues(new Uint8Array(6))].map(x => x.toString(16).padStart(2, '0')).join(''), t2 = [...crypto.getRandomValues(new Uint8Array(6))].map(x => x.toString(16).padStart(2, '0')).join('');
    await kv(env, 'cf_' + t1, JSON.stringify({ action: 'bc', arg: 'subs', exp: Date.now() + 600e3 })); await kv(env, 'cf_' + t2, JSON.stringify({ action: 'bc', arg: 'all', exp: Date.now() + 600e3 }));
    return show(env, chat, 'ru', { text: '👆 Предпросмотр рассылки.\n❓ <b>Подтвердите отправку</b>:', kb: [[b(`✅ Подписчикам канала (${num(a.s)})`, `AC:${t1}`)], [b(`✅ Всем пользователям бота (${num(a.n)})`, `AC:${t2}`)], [b('✖ Отмена', 'A:home')]] }, 0);
  }
  const isNew = !(await known(env, chat));
  if (cmd === 'start' && /^(sub_[a-z]+|f_[a-z]+_[a-z]+_[0-9a-z]+)$/.test(arg)) await qr(env, 'UPDATE users SET mode = ?2 WHERE chat_id = ?1', chat, 'pend:' + arg);
  if (isNew || cmd === 'language') {   // the first time: the logo, a greeting by name in both languages, the language (asked once)
    const name = from.first_name || '';
    const cap = `${T.uz.welcome(name)}\n\n${T.ru.welcome(name)}\n\nTilni tanlang · Выберите язык:`;
    if (cmd === 'language' && !isNew) return show(env, chat, 'ru', menu('ru', 'lang'), 0);
    const r = await tg(env, 'sendPhoto', { chat_id: chat, photo: (await kv(env, 'fid:welcome')) || FILES.welcome(), caption: cap, parse_mode: 'HTML', reply_markup: { inline_keyboard: menu('ru', 'lang').kb } });
    if (r.ok && r.result.photo) await kv(env, 'fid:welcome', r.result.photo.slice(-1)[0].file_id);
    if (!r.ok) return show(env, chat, 'ru', { text: cap, kb: menu('ru', 'lang').kb }, 0);
    return r;
  }
  const L = (await getLang(env, chat, from)) || 'ru', X = T[L];
  if (['help', 'settings'].includes(cmd)) return show(env, chat, L, menu(L, cmd), 0);
  const a = await access(env, chat, from);
  if (cmd === 'start' && !/^(sub_[a-z]+|f_[a-z]+_[a-z]+_[0-9a-z]+)$/.test(arg)) {   // every /start of a known user: the Osmon banner, the greeting by name in his saved language, the channel check, the menu
    const greet = HELLO[L](from.first_name || ''), ok = a === 'ok', kb = ok ? (await mainFor(env, chat, L, from)).kb : null;
    const r = await tg(env, 'sendPhoto', { chat_id: chat, photo: (await kv(env, 'fid:welcome')) || FILES.welcome(), caption: greet, parse_mode: 'HTML', ...(kb ? { reply_markup: { inline_keyboard: kb } } : {}) });
    if (r.ok && r.result && r.result.photo) await kv(env, 'fid:welcome', r.result.photo.slice(-1)[0].file_id);
    if (!ok) return show(env, chat, L, menu(L, 'gate', null, null, { note: a === 'paused' ? X.paused : a === 'err' ? X.gateErr : '' }), 0);
    if (!r.ok) return show(env, chat, L, { text: greet, kb }, 0);   // the banner could not be sent: the same greeting and menu as text
    return r;
  }
  if (a !== 'ok') return show(env, chat, L, menu(L, 'gate', null, null, { note: a === 'paused' ? X.paused : a === 'err' ? X.gateErr : '' }), 0);
  if (cmd === 'start') return afterAccess(env, chat, L, from, 0);   // /start sub_<category>: the channel link's category
  if (cmd === 'today') { const mp = await mainPlace(env, chat), got = mp && await dPlace(env, mp);
    if (got && got.p) return show(env, chat, L, { text: cardText(got.p, got.meta, L, admin), kb: cardKb(L, mp, true) }, 0); return todayReply(env, chat, L); }
  if (cmd === 'tomorrow') { const mp = await mainPlace(env, chat), got = mp && await dPlace(env, mp);
    if (got && got.p) return show(env, chat, L, { text: tomorrowText(got.p, got.meta, L, await isAdmin(env, from)), kb: [[b(DT[L].b.toPlace, `Dp:${L}:${mp}`)], nav(L, `h:${L}`)] }, 0);
    return show(env, chat, L, { text: `🌤 <b>${DT[L].tmr}</b>\n${DT[L].chooseFirst}`, kb: [[b(T[L].m.districts, `D:${L}`)], nav(L, `h:${L}`)] }, 0); }
  if (cmd === 'mountains') return mtnReply(env, chat, L);
  if (cmd === 'region') return districtView(env, chat, L, 'D', [null, L], 0, true);
  if (cmd === 'favorites') return favView(env, chat, L, 'F', [null, L], 0, true);
  if (!cmd && text.trim().length >= 2) {   // a typed name: the search of districts and cities (also after «🔎 Поиск»)
    if (urow && /^search:/.test(urow.mode || '')) await qr(env, 'UPDATE users SET mode = NULL WHERE chat_id = ?1', chat);
    const f = await searchPlaces(env, text.trim());
    if (f && f.length) return show(env, chat, L, { text: DT[L].found, kb: [...f.map(x => [b(`📍 ${x[L]} · ${x.region[L]}`, `Dp:${L}:${x.id}`)]), nav(L, `D:${L}`)] }, 0);
    if (f || (urow && /^search:/.test(urow.mode || ''))) return show(env, chat, L, { text: DT[L].notFound, kb: [[b(T[L].m.districts, `D:${L}`)], nav(L, `h:${L}`)] }, 0);
  }
  if (cmd === 'notifications') return show(env, chat, L, notifMenu(L, 'home', await getPrefs(env, chat)), 0);
  return afterAccess(env, chat, L, from, 0);   // /start and anything else: the main menu (or the category from a channel link)
}
// the channel's member updates: leaving pauses, joining resumes (no backlog: the queue drops notes older than 3 h and skips the paused)
export async function onMember(env, cm) {
  if (!cm || !cm.chat || cm.chat.id !== CHAN || !cm.new_chat_member || !cm.new_chat_member.user) return;
  const st = cm.new_chat_member.status, id = cm.new_chat_member.user.id, member = MEMBER.includes(st) || (st === 'restricted' && cm.new_chat_member.is_member === true);
  if (await q1(env, 'SELECT chat_id FROM users WHERE chat_id = ?1', id)) await setMember(env, id, member);
}

export default {
  async fetch(req, env, ctx) {
    if (req.method === 'GET' && new URL(req.url).pathname.replace(/\/$/, '') === '/app') return appPage();   // the mini app «Osmon · по часам» (the hourly map; the owner, 27.12.2026)
    if (req.method !== 'POST') return new Response('Osmon bot');
    const sec = await whSecret(env).catch(() => '');
    if (sec && (req.headers && req.headers.get ? req.headers.get('x-telegram-bot-api-secret-token') : null) !== sec) return new Response('forbidden', { status: 403 });
    const upd = await req.json().catch(() => null); if (!upd) return new Response('ok');
    if (upd.callback_query && upd.callback_query.message) {
      const work = onCallback(env, upd.callback_query, true).catch(e => logErr(env, 'callback', e));
      if (ctx && ctx.waitUntil) ctx.waitUntil(work); else await work;
      return new Response(JSON.stringify(answerFor(upd.callback_query)), { headers: { 'content-type': 'application/json' } });
    }
    const work = (async () => {
      try {
        if (upd.chat_member) return onMember(env, upd.chat_member);
        const m = upd.message; if (m && m.chat && m.chat.type === 'private') return await onMessage(env, m);
      } catch (e) {
        await logErr(env, 'message', e);
        const m = upd.message; if (m && m.chat) await tg(env, 'sendMessage', { chat_id: m.chat.id, text: T.ru.oops + '\n' + T.uz.oops });
      }
    })();
    if (ctx && ctx.waitUntil) ctx.waitUntil(work); else await work;
    return new Response('ok');
  },
  async scheduled(ev, env, ctx) {
    ctx.waitUntil((async () => {
      const step = async (n, f) => { try { return await f(); } catch (e) { await logErr(env, n, e); } };
      if (ev && ev.cron === FILM_CRON) { await step('films', () => postFilms(env)); return; }   // the off-grid minutes (Sunday 11:55, 12:02): only the film posts
      await kv(env, 'tick', iso());
      await step('commands', () => setupCommands(env)); await step('webhook', () => setupWebhook(env));
      await step('dispatch', () => dispatch(env)); await step('name', () => botName(env));
      const p = await step('short', () => postShort(env)); await step('week', () => postWeek(env)); await step('fog', () => postFog(env)); await step('mountains', () => postMountains(env)); await step('temp', () => postTemp(env)); await step('tempwatch', () => tempWatch(env)); await step('live', () => liveWatch(env)); await step('tempfix', () => tempReplace(env)); await step('temprecap', () => tempRecaption(env)); await step('films', () => postFilms(env)); await step('filmfix', () => refreshFilms(env)); await step('runwatch', () => runWatch(env)); await step('ecmwf', () => ecmwfWatch(env)); await step('builds', () => buildWatch(env)); await step('fresh', () => freshWatch(env));
      await step('autobackup', () => autoBackup(env)); await step('backup', () => backupTick(env));
      await step('briefing', () => briefing(env, p)); await step('daily', () => dailyTick(env)); await step('queue', () => drain(env));
    })());
  },
};
