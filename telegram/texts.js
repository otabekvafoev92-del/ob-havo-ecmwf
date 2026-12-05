// Osmon Ob Havo — the module of texts (stage 1). PURE functions: no network, no database, no Telegram calls.
// The bot gives normalised data in, gets Telegram HTML out. Nothing here changes a weather value: numbers are only rounded and written.
//
//   place : { name, country, region?, tz? }                       tz defaults to Asia/Tashkent
//   day   : { date:'YYYY-MM-DD', tmax, tmin, kind, nightKind?, pop, mm, wind, gust, dir (degrees), press, hum, feels:[a,b], vis (km), sunrise:'HH:MM', sunset:'HH:MM' }
//   meta  : { updated (ISO string or Date), models:['ECMWF',…], confidence:'high'|'mid'|'low', diverge:boolean }
//   every value may be missing: a line with no value is simply not shown (never "undefined", "NaN", "null" or an invented number).
// A builder returns { title, short, full, plain, conclusion, errors } — `short` fits a caption, `full` is the whole post, `plain` has no emoji (for official publication).

export const TZ = 'Asia/Tashkent';
const LANGS = ['ru', 'uz'];
const lg = l => (LANGS.includes(l) ? l : 'ru');

/* ---------- dictionaries ---------- */
export const D = {
  ru: {
    months: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
    wdays: ['воскресенье', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота'],
    wd3: ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'],
    kind: { clear: 'ясно', part: 'переменная облачность', cloud: 'облачно', rain: 'дождь', snow: 'снег', storm: 'гроза', fog: 'туман', dust: 'пыльная буря', ice: 'гололёд' },
    kindDry: { clear: 'ясно', part: 'переменная облачность', cloud: 'облачно', fog: 'туман', dust: 'пыльная буря' },
    dayWord: 'Днём', nightWord: 'Ночью', today: 'сегодня', tomorrow: 'завтра', todayCap: 'Сегодня', tomorrowCap: 'Завтра',
    titleToday: 'Погода сегодня', titleTomorrow: 'Погода завтра', titleHourly: 'Погода по часам', titleDays: n => `Погода на ${n} ${n === 7 ? 'дней' : n === 10 ? 'дней' : 'дней'}`,
    pop: 'Осадки', wind: 'Ветер', gust: 'Порывы', press: 'Давление', hum: 'Влажность', feels: 'Ощущается как', vis: 'Видимость', sunrise: 'Восход', sunset: 'Закат',
    ms: 'м/с', hpa: 'гПа', mm: 'мм', km: 'км', upTo: 'до', chance: 'вероятность', noPrecip: 'без осадков',
    dirs: ['северный', 'северо-восточный', 'восточный', 'юго-восточный', 'южный', 'юго-западный', 'западный', 'северо-западный'],
    updated: 'Обновлено', models: 'Модели', source: 'Источник', conclusion: 'Вывод', conclusionShort: 'Краткий вывод', main: 'Основной вывод',
    conf: { high: 'высокая', mid: 'средняя', low: 'низкая' }, confWord: 'Уверенность прогноза', diverge: 'Модели расходятся — прогноз может измениться.',
    details: 'Подробности — ниже', archive: 'Архивное видео', archivePhoto: 'Архивное фото', placeUnknown: 'Точное место съёмки уточняется', authorUnknown: 'Автор не указан', timeUnknown: 'время уточняется',
    photoSrc2: 'Фото', forecastWord: 'Прогноз', todayTime: 'Сегодня', author: 'Автор', photoSrc: 'Источник', videoSrc: 'Автор видео', srcUnknown: 'источник уточняется', onVideo: 'На видео',
    warnTitle: 'Возможное', warnEmoji: '⚠️', period: 'Наиболее вероятный период', area: 'Территория', recommend: 'Рекомендация',
    disclaimer: 'Это автоматическое уведомление Osmon Ob Havo на основе прогнозных моделей. Проверяйте официальные сообщения Узгидромета.',
    mapNote: 'Фактическое расположение и интенсивность явлений могут измениться.', period2: 'Период', model: 'Модель', modelRun: 'Запуск модели', units: 'Единицы', legend: 'Цвета',
    satTitle: 'Спутниковый снимок', satNote: 'Цвета изображения обработаны для лучшего отображения облачности. По обычному снимку нельзя судить об осадках.',
    time: 'Время', unavailable: 'Не удалось получить прогноз, попробуйте позже.', weekTitle: 'Итоги недели', monthTitle: 'Итоги месяца', norm: 'Климатическая норма', sources: 'Источники', periodWord: 'Период',
    temp: 'Температура', precip: 'Осадки', windDanger: 'Ветер и опасные явления', regions: 'Различия по областям', cmp: 'Что показывают модели?', prelim: 'Предварительный прогноз', higher: 'выше нормы', lower: 'ниже нормы', nearNorm: 'близко к норме',
    warmer: 'станет теплее', colder: 'станет холоднее', approx: 'примерно', dayN: 'дней',
  },
  uz: {
    months: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
    wdays: ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'],
    wd3: ['Yak', 'Dush', 'Sesh', 'Chor', 'Pay', 'Jum', 'Shan'],
    kind: { clear: 'ochiq osmon', part: 'o‘zgaruvchan bulutli', cloud: 'bulutli', rain: 'yomg‘ir', snow: 'qor', storm: 'momaqaldiroq', fog: 'tuman', dust: 'chang bo‘roni', ice: 'muzlama' },
    kindDry: { clear: 'ochiq osmon', part: 'o‘zgaruvchan bulutli', cloud: 'bulutli', fog: 'tuman', dust: 'chang bo‘roni' },
    dayWord: 'Kunduzi', nightWord: 'Kechasi', today: 'bugun', tomorrow: 'ertaga', todayCap: 'Bugun', tomorrowCap: 'Ertaga',
    titleToday: 'Bugungi ob-havo', titleTomorrow: 'Ertangi ob-havo', titleHourly: 'Soatbay ob-havo', titleDays: n => `${n} kunlik ob-havo`,
    pop: 'Yog‘in', wind: 'Shamol', gust: 'Shamol zarbalari', press: 'Atmosfera bosimi', hum: 'Namlik', feels: 'His etiladi', vis: 'Ko‘rinish', sunrise: 'Quyosh chiqishi', sunset: 'Quyosh botishi',
    ms: 'm/s', hpa: 'gPa', mm: 'mm', km: 'km', upTo: 'gacha', chance: 'ehtimoli', noPrecip: 'yog‘ingarchilik yo‘q',
    dirs: ['shimoliy', 'shimoli-sharqiy', 'sharqiy', 'janubi-sharqiy', 'janubiy', 'janubi-g‘arbiy', 'g‘arbiy', 'shimoli-g‘arbiy'],
    updated: 'Yangilangan', models: 'Modellar', source: 'Manba', conclusion: 'Xulosa', conclusionShort: 'Qisqa xulosa', main: 'Asosiy xulosa',
    conf: { high: 'yuqori', mid: 'o‘rtacha', low: 'past' }, confWord: 'Prognoz ishonchliligi', diverge: 'Modellar bir-biridan farq qilmoqda — prognoz o‘zgarishi mumkin.',
    details: 'Batafsil — pastda', archive: 'Arxiv video', archivePhoto: 'Arxiv surat', placeUnknown: 'Suratga olingan joy aniqlanmoqda', authorUnknown: 'Muallif ko‘rsatilmagan', timeUnknown: 'vaqti aniqlanmoqda',
    photoSrc2: 'Surat', forecastWord: 'Prognoz', todayTime: 'Bugun', author: 'Muallif', photoSrc: 'Manba', videoSrc: 'Video muallifi', srcUnknown: 'manba aniqlanmoqda', onVideo: 'Videoda',
    warnTitle: 'Ehtimoliy', warnEmoji: '⚠️', period: 'Eng ehtimoliy vaqt', area: 'Hudud', recommend: 'Tavsiya',
    disclaimer: 'Bu Osmon Ob Havo’ning prognoz modellari asosidagi avtomatik xabari. Rasmiy xabarlarni O‘zgidromet saytidan tekshiring.',
    mapNote: 'Hodisalarning haqiqiy joylashuvi va kuchi o‘zgarishi mumkin.', period2: 'Davr', model: 'Model', modelRun: 'Model ishga tushgan vaqt', units: 'Birliklar', legend: 'Ranglar',
    satTitle: 'Sun’iy yo‘ldosh surati', satNote: 'Rasm ranglari bulutlar yaxshiroq ko‘rinishi uchun qayta ishlangan. Oddiy suratga qarab yog‘in haqida xulosa qilib bo‘lmaydi.',
    time: 'Vaqt', unavailable: 'Prognozni olib bo‘lmadi, keyinroq urinib ko‘ring.', weekTitle: 'Hafta yakunlari', monthTitle: 'Oy yakunlari', norm: 'Iqlim me’yori', sources: 'Manbalar', periodWord: 'Davr',
    temp: 'Harorat', precip: 'Yog‘in', windDanger: 'Shamol va xavfli hodisalar', regions: 'Viloyatlar bo‘yicha farqlar', cmp: 'Modellar nimani ko‘rsatmoqda?', prelim: 'Dastlabki prognoz', higher: 'me’yordan yuqori', lower: 'me’yordan past', nearNorm: 'me’yorga yaqin',
    warmer: 'iliydi', colder: 'sovuydi', approx: 'taxminan', dayN: 'kun',
  },
};

/* ---------- safe text helpers ---------- */
export const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const num = v => (typeof v === 'number' && Number.isFinite(v) ? v : (typeof v === 'string' && v.trim() !== '' && Number.isFinite(+v) ? +v : null));
const has = v => num(v) !== null;
const MINUS = '−', DASH = '—', RANGE = '…', NB = ' ';
export const fT = v => { const n = num(v); if (n === null) return ''; const r = Math.round(n); return r > 0 ? `+${r}` : r < 0 ? `${MINUS}${-r}` : '0'; };   // +12, −7, 0 (no "−0")
export const fTrange = (a, b) => { const lo = has(a) && has(b) ? Math.min(a, b) : a, hi = has(a) && has(b) ? Math.max(a, b) : b, x = fT(lo), y = fT(hi); if (x && y) return x === y ? `${x}${NB}°C` : `${x}${RANGE}${y}${NB}°C`; return x || y ? `${x || y}${NB}°C` : ''; };
const fInt = v => { const n = num(v); return n === null ? '' : String(Math.round(n)); };
const fMm = (v, L) => { const n = num(v); if (n === null) return ''; const r = Math.round(n * 10) / 10; return `${String(r).replace('.', ',')} ${D[L].mm}`; };
const upTo = (v, L) => (L === 'uz' ? `${v} gacha` : `до ${v}`);
const fWindRange = (a, b, L) => { const x = num(a), y = num(b); if (x === null && y === null) return ''; if (x !== null && y !== null && Math.round(x) !== Math.round(y)) return `${Math.round(Math.min(x, y))}–${Math.round(Math.max(x, y))} ${D[L].ms}`; return `${Math.round(x !== null ? x : y)} ${D[L].ms}`; };

/** Telegram-safe cleaning: technical leftovers out, text readable. Never throws. */
export function sanitize(s) {
  let t = String(s == null ? '' : s);
  t = t.replace(/&nbsp;|&#x20;|&#32;|&#160;/gi, ' ').replace(/ {2,}/g, ' ').replace(/\\n/g, '\n').replace(/\\([^\\])/g, '$1').replace(/\\/g, '');
  t = t.replace(/\b(undefined|null|NaN)\b/g, '').replace(/[ \t]+\n/g, '\n').replace(/[ \t]{2,}/g, ' ').replace(/\n{3,}/g, '\n\n');
  return t.trim();
}
/** Do the HTML tags close in order? (only the tags Telegram allows here) */
export function tagsBalanced(html) {
  const st = []; const re = /<(\/?)(b|i|u|s|code|pre|blockquote|a|tg-spoiler)(\s[^>]*)?>/g; let m;
  while ((m = re.exec(html))) { if (m[1]) { if (st.pop() !== m[2]) return false; } else st.push(m[2]); }
  return st.length === 0;
}
const stripTags = h => h.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
export const plainLen = h => [...stripTags(h)].length;
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}\u{2190}-\u{21FF}\u{23E9}-\u{23FA}]/gu;
export const noEmoji = h => h.replace(EMOJI, '').replace(/^[ \t]+/gm, '').replace(/[ \t]{2,}/g, ' ').replace(/^\s*\n/gm, (m, o, s) => m).replace(/\n{3,}/g, '\n\n').trim();
export const quote = lines => { const body = lines.filter(l => l != null && l !== '').join('\n'); return body ? `<blockquote>${body}</blockquote>` : ''; };
const quoteP = paras => { const body = paras.filter(Boolean).join('\n\n'); return body ? `<blockquote>${body}</blockquote>` : ''; };

/* ---------- dates: always in the city's own zone (default Asia/Tashkent) ---------- */
export function zoned(d, tz = TZ) {
  const x = d instanceof Date ? d : new Date(d); if (Number.isNaN(+x)) return null;
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(x).map(q => [q.type, q.value]));
  return { y: +p.year, mo: +p.month, d: +p.day, h: +p.hour, mi: +p.minute, iso: `${p.year}-${p.month}-${p.day}`, hm: `${p.hour}:${p.minute}` };
}
const dateParts = iso => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); if (!m) return null; const dt = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 12)); return { y: +m[1], mo: +m[2], d: +m[3], wd: dt.getUTCDay() }; };
export const fDate = (iso, L, withWd = true) => { const p = dateParts(iso); if (!p) return ''; const X = D[lg(L)]; return `${p.d} ${X.months[p.mo - 1]}${withWd ? `, ${X.wdays[p.wd]}` : ''}`; };
export const fDateShort = (iso, L) => { const p = dateParts(iso); if (!p) return ''; const X = D[lg(L)]; return `${X.wd3[p.wd]}, ${p.d} ${X.months[p.mo - 1].slice(0, 3)}`; };
export const fUpdated = (u, tz, L) => { const z = zoned(u, tz || TZ); if (!z) return ''; return `${String(z.d).padStart(2, '0')}.${String(z.mo).padStart(2, '0')}.${z.y}, ${z.hm}`; };
const tzLabel = tz => tz || TZ;

/* ---------- weather words ---------- */
const WXI = { clear: '☀️', part: '🌤', cloud: '☁️', rain: '🌧', snow: '❄️', storm: '⛈', fog: '🌫', dust: '🌪', ice: '🧊' };
export const wxKind = c => (c >= 95 ? 'storm' : (c >= 71 && c <= 77) || c === 85 || c === 86 ? 'snow' : (c >= 56 && c <= 57) || (c >= 66 && c <= 67) ? 'ice' : (c >= 51 && c <= 67) || (c >= 80 && c <= 82) ? 'rain' : c === 45 || c === 48 ? 'fog' : c === 3 ? 'cloud' : c === 1 || c === 2 ? 'part' : 'clear');
const icon = k => WXI[k] || WXI.clear;
const dirWord = (deg, L) => { const n = num(deg); if (n === null) return ''; return D[lg(L)].dirs[Math.round((((n % 360) + 360) % 360) / 45) % 8]; };
const kindText = (k, L, dry) => (D[lg(L)].kind[k] || D[lg(L)].kindDry[k] || '');

/** The sentence about precipitation. Never speaks of precipitation when the chance and the amount are zero. */
function precipText(d, L) {
  const X = D[lg(L)], p = num(d.pop), mm = num(d.mm);
  if (p === null && mm === null) return '';
  if ((p === null || p < 10) && (mm === null || mm < 0.1)) return X.noPrecip;
  const a = p !== null ? `${X.chance} ${Math.round(p)}%` : '';
  const b = mm !== null && mm >= 0.1 ? upTo(fMm(mm, L), L) : '';
  return [a, b].filter(Boolean).join(', ');
}
function windText(d, L, short) {
  const X = D[lg(L)], w = num(d.wind), g = num(d.gust);
  if (w === null && g === null) return { wind: '', gust: '' };
  const dir = dirWord(d.dir, L);
  const wr = Array.isArray(d.windRange) ? fWindRange(d.windRange[0], d.windRange[1], L) : fWindRange(w, null, L);
  const wind = w !== null || Array.isArray(d.windRange) ? `${dir ? dir + ', ' : ''}${wr}` : '';
  const gust = g !== null && (w === null || Math.round(g) > Math.round(w)) ? upTo(`${Math.round(g)} ${X.ms}`, L) : '';
  return { wind, gust };
}

/* ---------- the conclusion: what happens, where, when, how likely, what it means ---------- */
export function conclusion(day, L, meta = {}, next = null) {
  L = lg(L); const X = D[L]; const parts = [];
  const k = day.kind || 'clear', p = num(day.pop), mm = num(day.mm), g = num(day.gust), w = num(day.wind), tmax = num(day.tmax), tmin = num(day.tmin), vis = num(day.vis);
  const wet = (p !== null && p >= 40) || (mm !== null && mm >= 1) || ['rain', 'snow', 'storm', 'ice'].includes(k);
  const T = {
    ru: {
      calm: 'существенных изменений погоды не ожидается', dry: 'день будет сухим', rainy: 'вероятен дождь, при выходе из дома лучше взять зонт', snowy: 'ожидается снег, на дорогах возможны скользкие участки', storm: 'возможна гроза: во время неё лучше не находиться на открытой местности',
      windy: 'ветер временами усилится — закрепите лёгкие предметы и будьте осторожны рядом с деревьями', fog: 'возможен туман, видимость на дорогах снизится', ice: 'возможен гололёд, на тротуарах и дорогах будет скользко', heat: 'будет жарко: пейте больше воды и избегайте долгого пребывания на солнце',
      frost: 'ожидается мороз: потребуется тёплая одежда', cold: 'вечером и утром потребуется тёплая одежда', warm: 'днём будет тепло', cool: 'день будет прохладным', mild: 'день будет умеренно тёплым', diverge: 'модели расходятся, поэтому прогноз может уточняться', low: 'сценарий предварительный, более точная оценка появится после следующих обновлений моделей', dust: 'возможна пыль в воздухе — людям с аллергией и астмой лучше ограничить пребывание на улице',
    },
    uz: {
      calm: 'ob-havoda sezilarli o‘zgarish kutilmaydi', dry: 'kun quruq o‘tadi', rainy: 'yomg‘ir yog‘ishi mumkin, uydan chiqayotganda soyabon olgan ma’qul', snowy: 'qor yog‘ishi kutilmoqda, yo‘llarda sirpanchiq joylar bo‘lishi mumkin', storm: 'momaqaldiroq bo‘lishi mumkin: bunda ochiq joyda turmagan ma’qul',
      windy: 'shamol vaqti-vaqti bilan kuchayadi — yengil narsalarni mahkamlang va daraxtlar yonida ehtiyot bo‘ling', fog: 'tuman bo‘lishi mumkin, yo‘llarda ko‘rinish yomonlashadi', ice: 'muzlama bo‘lishi mumkin, yo‘l va yo‘laklar sirpanchiq bo‘ladi', heat: 'havo issiq bo‘ladi: ko‘proq suv iching va quyoshda uzoq turmang',
      frost: 'sovuq kutilmoqda: iliq kiyim kerak bo‘ladi', cold: 'ertalab va kechqurun iliq kiyim kerak bo‘ladi', warm: 'kunduzi iliq bo‘ladi', cool: 'kun salqin bo‘ladi', mild: 'kun mo‘tadil iliq bo‘ladi', diverge: 'modellar bir-biridan farq qiladi, shuning uchun prognoz aniqlashtirilishi mumkin', low: 'stsenariy dastlabki, aniqroq baho modellarning keyingi yangilanishlaridan so‘ng paydo bo‘ladi', dust: 'havoda chang bo‘lishi mumkin — allergiya va astma bilan og‘rigan odamlar ko‘chada kamroq bo‘lgani ma’qul',
    },
  }[L];
  const first = [];
  if (k === 'storm') first.push(T.storm);
  else if (k === 'ice') first.push(T.ice);
  else if (k === 'snow') first.push(T.snowy);
  else if (k === 'rain' || wet) first.push(T.rainy);
  else if (k === 'fog' || (vis !== null && vis < 1)) first.push(T.fog);
  else if (k === 'dust') first.push(T.dust);
  if ((g !== null && g >= 15) || (w !== null && w >= 10)) first.push(T.windy);
  if (!first.length) first.push(tmax !== null && tmax >= 35 ? T.heat : tmax !== null && tmax <= -5 ? T.frost : T.calm);
  if (!wet && !first.includes(T.heat) && !first.includes(T.frost)) {
    if (tmax !== null && tmax >= 35) first.push(T.heat);
    else if (tmax !== null && tmax <= -5) first.push(T.frost);
    else if (tmax !== null && tmin !== null) first.push(tmax >= 22 ? T.warm : tmax >= 8 ? (tmin <= 3 ? T.mild + (L === 'ru' ? '. Утром и вечером потребуется тёплая одежда' : '. Ertalab va kechqurun iliq kiyim kerak bo‘ladi') : T.mild) : T.cool);
    if (!wet && k === 'clear' && first.length === 1 && first[0] === T.calm) first.splice(1, 0, T.dry);
  }
  if (meta.diverge) first.push(T.diverge); else if (meta.confidence === 'low') first.push(T.low);
  return first.map(x => x.charAt(0).toUpperCase() + x.slice(1)).join('. ') + '.';
}

/* ---------- blocks ---------- */
function headline(title, place, dateLine, L) {
  const nm = place && place.name ? place.name : '';
  const where = place && place.country && nm && !nm.includes(place.country) ? `${nm}, ${place.country}` : nm;
  return { head: `<b>${esc(title)}${where ? ` ${DASH} ${esc(where)}` : ''}</b>`, date: dateLine };
}
function sourcesLine(meta, L, tz, forecastOnly = false) {   // forecastOnly: under a photo or a video — only "Forecast: models"
  const X = D[lg(L)]; const out = [];
  const u = !forecastOnly && meta && meta.updated ? fUpdated(meta.updated, tz, L) : '';
  if (u) out.push(`🕒 ${X.updated}: ${u.split(', ')[1] || u}, ${tzLabel(tz)}`.replace(/(\d{2}\.\d{2}\.\d{4}), /, ''));
  const ms = (meta && Array.isArray(meta.models) ? meta.models : []).filter(Boolean);
  if (ms.length) out.push(`${forecastOnly ? X.forecastWord : X.models}: ${esc(ms.length > 1 ? ms.slice(0, -1).join(', ') + (L === 'ru' ? ' и ' : ' va ') + ms[ms.length - 1] : ms[0])}`);
  return out.join('\n');
}
const confLine = (meta, L) => (meta && meta.confidence && D[lg(L)].conf[meta.confidence] ? `${D[lg(L)].confWord}: ${D[lg(L)].conf[meta.confidence]}.` : '');

/** One day, as the whole post. `which` = 'today' | 'tomorrow'. */
export function dayPost(which, place, day, meta, L, opts = {}) {
  L = lg(L); const X = D[L]; const tz = (place && place.tz) || TZ;
  const kd = day.kind || 'clear', kn = day.nightKind || (['rain', 'snow', 'storm', 'ice'].includes(kd) ? null : kd);   // no invented night weather
  const title = `${icon(kd)} ${which === 'today' ? X.titleToday : X.titleTomorrow}`;
  const h = headline(`${which === 'today' ? X.titleToday : X.titleTomorrow}`, place, '', L);
  const dayStr = has(day.tmax) ? `${X.dayWord}: ${fTrange(day.tmax, has(day.tmaxLow) ? day.tmaxLow : day.tmax)}, ${kindText(kd, L)}` : '';
  const nightStr = has(day.tmin) ? `${X.nightWord}: ${fTrange(day.tmin, has(day.tminHigh) ? day.tminHigh : day.tmin)}${kn ? ', ' + kindText(kn, L) : ''}` : '';
  const pt = precipText(day, L), wd = windText(day, L);
  const body = quoteP([[dayStr && `${icon(kd)} ${dayStr}`, nightStr && `${!kn || kn === 'clear' ? '🌙' : icon(kn)} ${nightStr}`].filter(Boolean).join('\n')]);
  const details = [
    pt && `🌧 ${X.pop}: ${pt}`,
    wd.wind && `💨 ${X.wind}: ${wd.wind}`,
    wd.gust && `⚠️ ${X.gust}: ${wd.gust}`,
    has(day.hum) && `💧 ${X.hum}: ${fInt(day.hum)}%`,
    has(day.press) && `🔵 ${X.press}: ${fInt(day.press)} ${X.hpa}`,
    Array.isArray(day.feels) && has(day.feels[0]) && `🌡 ${X.feels}: ${fTrange(day.feels[0], day.feels[1])}`,
    has(day.vis) && day.vis < 5 && `👁 ${X.vis}: ${fInt(day.vis)} ${X.km}`,
    day.sunrise && `🌅 ${X.sunrise}: ${esc(day.sunrise)}`, day.sunset && `🌇 ${X.sunset}: ${esc(day.sunset)}`,
  ].filter(Boolean);
  const concl = conclusion(day, L, meta);
  const dateLine = day.date ? `📅 ${fDate(day.date, L)}` : '';
  const src = sourcesLine(meta, L, tz);
  const headBlock = [`${icon(kd)} ${h.head}`, dateLine].filter(Boolean).join('\n');
  const fullTxt = sanitize([headBlock, body, details.join('\n'), `📌 <b>${X.conclusionShort}:</b> ${esc(concl)}`, confLine(meta, L) && `<i>${confLine(meta, L)}</i>`, meta && meta.diverge && `<i>${X.diverge}</i>`, src].filter(Boolean).join('\n\n'));
  const shortTxt = sanitize([headBlock, body, [pt && `🌧 ${X.pop}: ${pt}`, wd.wind && `💨 ${X.wind}: ${wd.wind}`].filter(Boolean).join('\n'), src && src.split('\n')[0]].filter(Boolean).join('\n\n'));
  return finish({ title, short: shortTxt, full: fullTxt, conclusion: concl }, { place, day, meta, L, kind: which, ...opts });
}
export const todayPost = (place, day, meta, L, opts) => dayPost('today', place, day, meta, L, opts);
export const tomorrowPost = (place, day, meta, L, opts) => dayPost('tomorrow', place, day, meta, L, opts);

/** Hourly forecast: hours = [{ time:'HH:MM', t, kind, pop, wind }] in the city's zone; shown as short lines (no table). */
export function hourlyPost(place, date, hours, meta, L, step = 3, opts = {}) {
  L = lg(L); const X = D[L]; const tz = (place && place.tz) || TZ;
  const rows = (hours || []).filter(h => h && h.time && has(h.t)).filter((h, i) => i % step === 0).map(h =>
    `${esc(h.time)} · ${fT(h.t)}${NB}°C · ${icon(h.kind || 'clear')}${has(h.pop) && h.pop >= 20 ? ` · ${Math.round(h.pop)}%` : ''}${has(h.wind) ? ` · ${Math.round(h.wind)} ${X.ms}` : ''}`);
  const h = headline(X.titleHourly, place, '', L);
  const ts = (hours || []).map(x => num(x.t)).filter(v => v !== null), rainy = (hours || []).filter(x => has(x.pop) && x.pop >= 40);
  const first = ts.length ? `${fTrange(Math.min(...ts), Math.max(...ts))}` : '';
  const concl = !ts.length ? '' : rainy.length ? (L === 'ru' ? `Осадки вероятнее всего в районе ${rainy[0].time}. При выходе из дома лучше взять зонт.` : `Yog‘in ehtimoli ${rainy[0].time} atrofida yuqori. Uydan chiqayotganda soyabon olgan ma’qul.`) : (L === 'ru' ? 'Существенных осадков в ближайшие часы не ожидается.' : 'Yaqin soatlarda sezilarli yog‘in kutilmaydi.');
  const full = sanitize([`🕐 ${h.head}`, date ? `📅 ${fDate(date, L)}` : '', quoteP([first && `${X.temp}: ${first}`]), rows.join('\n'), concl && `📌 <b>${X.conclusionShort}:</b> ${esc(concl)}`, sourcesLine(meta, L, tz)].filter(Boolean).join('\n\n').replace(/(<b>[^\n]*<\/b>)\n\n(📅)/, '$1\n$2'));
  const short = sanitize([`🕐 ${h.head}`, quoteP([first && `${X.temp}: ${first}`]), concl && esc(concl)].filter(Boolean).join('\n\n'));
  return finish({ title: `🕐 ${X.titleHourly}`, short, full, conclusion: concl }, { place, meta, L, kind: 'hourly', ...opts });
}

/** 7 / 10 / 15 days: one short line per day; days 6–10 are "medium", 11–15 "preliminary". */
export function daysPost(place, days, meta, L, n = 7, opts = {}) {
  L = lg(L); const X = D[L]; const tz = (place && place.tz) || TZ; const list = (days || []).slice(0, n).filter(d => d && d.date);
  const rows = list.map((d, i) => `${icon(d.kind || 'clear')} <b>${esc(fDateShort(d.date, L))}</b> · ${has(d.tmin) ? fTrange(d.tmin, d.tmax) : fTrange(d.tmax, d.tmax)}${has(d.pop) && d.pop >= 20 ? ` · ☂ ${Math.round(d.pop)}%` : ''}${has(d.gust) && d.gust >= 12 ? ` · 💨 ${Math.round(d.gust)} ${X.ms}` : ''}${i >= 10 ? ' *' : ''}`);
  const tm = list.filter(d => has(d.tmax)), wetDays = list.filter(d => has(d.pop) && d.pop >= 40).map(d => fDate(d.date, L, false));
  const warm = tm.length ? tm.reduce((a, b) => (b.tmax > a.tmax ? b : a)) : null, cold = tm.length ? tm.reduce((a, b) => (b.tmax < a.tmax ? b : a)) : null;
  const trend = tm.length >= 4 ? (tm[tm.length - 1].tmax - tm[0].tmax >= 3 ? X.warmer : tm[0].tmax - tm[tm.length - 1].tmax >= 3 ? X.colder : '') : '';
  const L1 = L === 'ru'
    ? [trend && `${trend[0].toUpperCase()}${trend.slice(1)}`, wetDays.length ? `осадки вероятны: ${wetDays.slice(0, 4).join(', ')}` : 'существенных осадков не ожидается', warm && cold && warm.date !== cold.date ? `самый тёплый день — ${fDate(warm.date, L, false)} (${fT(warm.tmax)} °C), самый холодный — ${fDate(cold.date, L, false)} (${fT(cold.tmax)} °C)` : ''].filter(Boolean)
    : [trend && `${trend[0].toUpperCase()}${trend.slice(1)}`, wetDays.length ? `yog‘in ehtimoli: ${wetDays.slice(0, 4).join(', ')}` : 'sezilarli yog‘in kutilmaydi', warm && cold && warm.date !== cold.date ? `eng iliq kun — ${fDate(warm.date, L, false)} (${fT(warm.tmax)} °C), eng sovuq kun — ${fDate(cold.date, L, false)} (${fT(cold.tmax)} °C)` : ''].filter(Boolean);
  const concl = L1.map(x => x.charAt(0).toUpperCase() + x.slice(1)).join('. ') + (L1.length ? '.' : '');
  const note = n > 10 ? (L === 'ru' ? '* Дни 11–15 — предварительный прогноз: чем дальше срок, тем выше вероятность изменений.' : '* 11–15-kunlar — dastlabki prognoz: muddat qancha uzoq bo‘lsa, o‘zgarish ehtimoli shuncha yuqori.') : n > 5 ? (L === 'ru' ? 'Чем дальше срок, тем выше вероятность изменения прогноза.' : 'Muddat qancha uzoq bo‘lsa, prognoz o‘zgarishi ehtimoli shuncha yuqori.') : '';
  const h = headline(X.titleDays(n), place, '', L);
  const full = sanitize([`📆 ${h.head}`, quoteP([concl && esc(concl)]), rows.join('\n'), note && `<i>${esc(note)}</i>`, confLine(meta, L) && `<i>${confLine(meta, L)}</i>`, sourcesLine(meta, L, tz)].filter(Boolean).join('\n\n'));
  const short = sanitize([`📆 ${h.head}`, quoteP([concl && esc(concl)]), note && `<i>${esc(note)}</i>`].filter(Boolean).join('\n\n'));
  return finish({ title: `📆 ${X.titleDays(n)}`, short, full, conclusion: concl }, { place, meta, L, kind: 'days', ...opts });
}

/** Comparison of models: [{ name:'ECMWF', t, pop, text? }]. Quiet wording when they disagree. */
export function modelsPost(place, models, meta, L, opts = {}) {
  L = lg(L); const X = D[L]; const tz = (place && place.tz) || TZ; const ms = (models || []).filter(m => m && m.name && has(m.t));
  const lines = ms.map(m => `— ${esc(m.name)}: ${fT(m.t)}${NB}°C${m.text ? `, ${esc(m.text)}` : has(m.pop) ? (m.pop >= 40 ? `, ${X.pop.toLowerCase()} ${Math.round(m.pop)}%` : `, ${X.noPrecip}`) : ''}`);
  const ts = ms.map(m => m.t), spread = ts.length ? Math.max(...ts) - Math.min(...ts) : 0, dry = ms.filter(m => has(m.pop) && m.pop < 40).length, wet = ms.length - dry;
  const diverge = (meta && meta.diverge) || spread >= 4 || (ms.length >= 3 && dry > 0 && wet > 0 && Math.min(dry, wet) >= 2);
  const conf = diverge ? (spread >= 6 ? 'low' : 'mid') : 'high';
  const text = L === 'ru'
    ? (diverge ? 'Прогнозные модели заметно расходятся. Прогноз может измениться после следующих обновлений.' : `Модели в целом согласны: разброс температуры около ${Math.round(spread)} °C.`)
    : (diverge ? 'Prognoz modellari sezilarli farq qilmoqda. Prognoz keyingi yangilanishlardan so‘ng o‘zgarishi mumkin.' : `Modellar umuman bir fikrda: harorat farqi taxminan ${Math.round(spread)} °C.`);
  const full = sanitize([`📊 <b>${X.cmp}</b>`, lines.join('\n'), quoteP([text]), `${X.confWord}: ${X.conf[conf]}.`, sourcesLine(meta, L, tz)].filter(Boolean).join('\n\n'));
  const short = sanitize([`📊 <b>${X.cmp}</b>`, quoteP([text]), `${X.confWord}: ${X.conf[conf]}.`].join('\n\n'));
  return finish({ title: `📊 ${X.cmp}`, short, full, conclusion: text, confidence: conf }, { place, meta, L, kind: 'models', ...opts });
}

/** The alert. Never "official": always the disclaimer; one model alone is not enough (`models` = how many confirm). */
export function warningPost(place, w, meta, L, opts = {}) {
  L = lg(L); const X = D[L]; const confirm = num(w && w.confirm), total = num(w && w.of);
  if (confirm !== null && total !== null && total > 1 && confirm < 2) return { title: '', short: '', full: '', plain: '', conclusion: '', errors: [{ code: 'one-model', fatal: true, msg: 'a single model does not confirm the phenomenon' }], skipped: true };
  const T = {
    ru: { wind: 'Возможное усиление ветра', rain: 'Возможны сильные осадки', storm: 'Возможна гроза', snow: 'Возможен сильный снегопад', ice: 'Возможен гололёд', fog: 'Возможен туман', heat: 'Возможна сильная жара', frost: 'Возможен сильный мороз', dust: 'Возможна пыльная буря', hail: 'Возможен град' },
    uz: { wind: 'Shamol kuchayishi mumkin', rain: 'Kuchli yog‘in bo‘lishi mumkin', storm: 'Momaqaldiroq bo‘lishi mumkin', snow: 'Kuchli qor yog‘ishi mumkin', ice: 'Muzlama bo‘lishi mumkin', fog: 'Tuman bo‘lishi mumkin', heat: 'Kuchli issiq bo‘lishi mumkin', frost: 'Qattiq sovuq bo‘lishi mumkin', dust: 'Chang bo‘roni bo‘lishi mumkin', hail: 'Do‘l yog‘ishi mumkin' },
  }[L];
  const REC = {
    ru: { wind: 'закрепите лёгкие предметы на балконах и будьте осторожны рядом с деревьями и рекламными конструкциями', rain: 'избегайте подтопляемых участков и снижайте скорость на дороге', storm: 'во время грозы не находитесь на открытой местности и рядом с одиночными деревьями', snow: 'соблюдайте дистанцию на дороге и заранее проверьте шины', ice: 'будьте осторожны на тротуарах и дорогах, избегайте резких манёвров', fog: 'снизьте скорость и включите противотуманные фары', heat: 'пейте больше воды и избегайте долгого пребывания на солнце', frost: 'оденьтесь теплее и ограничьте время на улице', dust: 'по возможности оставайтесь в помещении, закройте окна', hail: 'по возможности оставьте автомобиль в укрытии' },
    uz: { wind: 'balkondagi yengil narsalarni mahkamlang, daraxt va reklama konstruksiyalari yonida ehtiyot bo‘ling', rain: 'suv bosishi mumkin bo‘lgan joylardan uzoq turing va yo‘lda tezlikni kamaytiring', storm: 'momaqaldiroq paytida ochiq joyda va yakka daraxtlar yonida turmang', snow: 'yo‘lda masofani saqlang va shinalarni oldindan tekshiring', ice: 'yo‘l va yo‘laklarda ehtiyot bo‘ling, keskin manevrlardan saqlaning', fog: 'tezlikni kamaytiring va tumanga qarshi faralarni yoqing', heat: 'ko‘proq suv iching va quyoshda uzoq turmang', frost: 'iliqroq kiyining va ko‘chada kamroq bo‘ling', dust: 'imkon qadar uyda qoling, derazalarni yoping', hail: 'imkon bo‘lsa, avtomobilni panohga qo‘ying' },
  }[L];
  const kind = w && T[w.type] ? w.type : null;
  if (!kind) return { title: '', short: '', full: '', plain: '', conclusion: '', errors: [{ code: 'bad-type', fatal: true, msg: 'unknown phenomenon' }], skipped: true };
  const parts = [`⚠️ <b>${T[kind]}</b>`];
  const lead = esc(w.text || '');
  const body = lead ? quoteP([lead]) : '';
  const meta2 = [w.period && `${X.period}: ${esc(w.period)}`, w.area && `${X.area}: ${esc(w.area)}`, w.confidence && D[L].conf[w.confidence] && `${L === 'ru' ? 'Уверенность' : 'Ishonchlilik'}: ${D[L].conf[w.confidence]}`].filter(Boolean).join('\n');
  const full = sanitize([parts[0], body, meta2, `📌 <b>${X.recommend}:</b> ${esc(REC[kind])}.`, `<i>${X.disclaimer}</i>`].filter(Boolean).join('\n\n'));
  return finish({ title: `⚠️ ${T[kind]}`, short: sanitize([parts[0], body, `<i>${X.disclaimer}</i>`].filter(Boolean).join('\n\n')), full, conclusion: REC[kind] }, { place, meta, L, kind: 'warning', warning: true, ...opts });
}

/** Under a photo. `p`: { what, place, when:'YYYY-MM-DD' | null, time?, author?, archive?, why?, next? } — nothing is invented: unknown parts get the honest "being clarified". */
export function photoCaption(p, meta, L, nowIso) {
  L = lg(L); const X = D[L]; const today = zoned(nowIso || new Date(), TZ);
  const isArchive = p.archive === true || (p.when && today && p.when < today.iso);
  const title = p.title ? `<b>${esc(p.title)}</b>` : '';
  const lead = [p.what && esc(p.what), p.why && esc(p.why)].filter(Boolean).join(' ');
  const info = [`📍 ${esc(p.place || X.placeUnknown)}`, `📅 ${p.when ? fDate(p.when, L, false) + (p.time ? `, ${esc(p.time)}` : '') : esc(X.timeUnknown[0].toUpperCase() + X.timeUnknown.slice(1))}${isArchive ? ` · ${X.archivePhoto}` : ''}`, (p.author ? `📷 ${X.photoSrc2}: ${esc(p.author)}` : `📷 ${X.authorUnknown}`)].join('\n');
  const concl = p.next ? esc(p.next) : '';
  const src = sourcesLine(meta, L, TZ, true);
  const full = sanitize([title, quoteP([lead]), concl, info, src].filter(Boolean).join('\n\n'));
  const short = sanitize([title, quoteP([lead]), info].filter(Boolean).join('\n\n'));
  return finish({ title: p.title || '', short, full, conclusion: concl }, { meta, L, kind: 'photo', archive: isArchive });
}

/** Under a video: short; "on the video", never "live"; archive mark when it was not shot today. */
export function videoCaption(v, meta, L, nowIso) {
  L = lg(L); const X = D[L]; const today = zoned(nowIso || new Date(), TZ);
  const isArchive = v.archive === true || (v.when && today && v.when < today.iso);
  const title = v.title ? `<b>${esc(v.title)}</b>` : '';
  const lead = esc(v.what || '');
  const concl = v.next ? esc(v.next) : '';
  const when = v.when ? `${v.when === (today && today.iso) ? X.todayTime : fDate(v.when, L, false)}${v.time ? `, ${esc(v.time)}` : `, ${X.timeUnknown}`}` : `${X.todayTime}, ${X.timeUnknown}`;
  const info = [`📍 ${esc(v.place || X.placeUnknown)}`, `🕒 ${when}${isArchive ? ` · ${X.archive}` : ''}`, `🎥 ${X.videoSrc}: ${esc(v.author || X.srcUnknown)}`].join('\n');
  const full = sanitize([title, quoteP([lead]), concl, info, sourcesLine(meta, L, TZ, true)].filter(Boolean).join('\n\n'));
  const short = sanitize([title, quoteP([lead]), info].filter(Boolean).join('\n\n'));
  return finish({ title: v.title || '', short, full, conclusion: concl }, { meta, L, kind: 'video', archive: isArchive });
}

/** Under a map: name, period, model, run time, units, colours, and the warning that the forecast may change. */
export function mapCaption(m, meta, L) {
  L = lg(L); const X = D[L];
  const lead = quoteP([esc(m.text || ''), `<i>${X.mapNote}</i>`].filter(Boolean));
  const info = [m.period && `${X.period2}: ${esc(m.period)}`, m.model && `${X.model}: ${esc(m.model)}`, m.run && `${X.modelRun}: ${esc(m.run)}`, m.units && `${X.units}: ${esc(m.units)}`, m.legend && `${X.legend}: ${esc(m.legend)}`].filter(Boolean).join('\n');
  const full = sanitize([`${m.emoji || '🗺'} <b>${esc(m.title || '')}</b>`, lead, info, sourcesLine(meta, L, TZ)].filter(Boolean).join('\n\n'));
  const short = sanitize([`${m.emoji || '🗺'} <b>${esc(m.title || '')}</b>`, lead, [m.period && `${X.period2}: ${esc(m.period)}`, m.model && `${X.model}: ${esc(m.model)}`].filter(Boolean).join('\n')].filter(Boolean).join('\n\n'));
  return finish({ title: m.title || '', short, full, conclusion: m.text || '' }, { meta, L, kind: 'map' });
}

/** Under a satellite image: it never claims rain from an ordinary picture. */
export function satelliteCaption(s, meta, L) {
  L = lg(L); const X = D[L];
  const lead = quoteP([esc(s.text || '')]);
  const info = [`${L === 'ru' ? 'Снимок' : 'Surat'}: ${esc(s.source || '')}`, s.time && `${X.time}: ${esc(s.time)}, ${TZ}`, `<i>${X.satNote}</i>`].filter(Boolean).join('\n');
  const full = sanitize([`🛰 <b>${esc(s.title || X.satTitle)}</b>`, lead, info].filter(Boolean).join('\n\n'));
  return finish({ title: s.title || X.satTitle, short: full, full, conclusion: s.text || '' }, { meta, L, kind: 'satellite' });
}

/** Weekly / monthly review: a short quote, then sections. `r`: { period, norm, temp, precip, wind, regions, verdict, anomaly, sources:[…] } */
export function reviewPost(r, L, monthly = false) {
  L = lg(L); const X = D[L];
  const sec = (e, name, txt) => (txt ? `${e} <b>${name}</b>\n${esc(txt)}` : '');
  const full = sanitize([`📊 <b>${monthly ? X.monthTitle : X.weekTitle}${r.place ? ` ${DASH} ${esc(r.place)}` : ''}</b>`, quoteP([esc(r.summary || '')]), sec('🌡', X.temp, r.temp), sec('🌧', X.precip, r.precip), sec('💨', X.windDanger, r.wind), sec('🗺', X.regions, r.regions), sec('📌', X.conclusion, r.verdict),
    [r.period && `${X.periodWord}: ${esc(r.period)}`, r.norm && `${X.norm}: ${esc(r.norm)}`, r.sources && r.sources.length && `${X.sources}: ${esc(r.sources.join(', '))}`].filter(Boolean).join('\n')].filter(Boolean).join('\n\n'));
  const short = sanitize([`📊 <b>${monthly ? X.monthTitle : X.weekTitle}</b>`, quoteP([esc(r.summary || '')]), r.verdict && `📌 ${esc(r.verdict)}`].filter(Boolean).join('\n\n'));
  return finish({ title: monthly ? X.monthTitle : X.weekTitle, short, full, conclusion: r.verdict || '' }, { L, kind: 'review' });
}

/* ---------- delivery: caption + the details as the next message ---------- */
export const CAPTION_LIMIT = 1024, MESSAGE_LIMIT = 4096;
/** { caption, rest:[messages] }: the whole post if it fits the caption, else the short one + "Details — below" and the full post as the next message(s). */
export function deliver(post, L, limit = CAPTION_LIMIT) {
  L = lg(L); const X = D[L];
  if (plainLen(post.full) <= limit) return { caption: post.full, rest: [] };
  const add = `\n\n<i>${X.details}</i>`;
  let cap = post.short;
  if (plainLen(cap + add) > limit) cap = shrink(cap, limit - plainLen(add));
  return { caption: sanitize(cap + add), rest: splitMessage(post.full) };
}
function shrink(html, max) {   // cut at a paragraph border, keeping the tags in balance
  const paras = html.split('\n\n'); let out = [];
  for (const p of paras) { if (plainLen([...out, p].join('\n\n')) > max) break; out.push(p); }
  let s = out.join('\n\n'); if (!s) s = [...stripTags(html)].slice(0, Math.max(0, max - 1)).join('') + RANGE, s = esc(s);
  return tagsBalanced(s) ? s : esc(stripTags(s));
}
export function splitMessage(html, limit = MESSAGE_LIMIT) {
  if (plainLen(html) <= limit) return [html];
  const out = []; let cur = '';
  for (const p of html.split('\n\n')) { if (cur && plainLen(cur + '\n\n' + p) > limit) { out.push(cur); cur = ''; } cur = cur ? cur + '\n\n' + p : p; }
  if (cur) out.push(cur);
  return out.map(x => (tagsBalanced(x) ? x : esc(stripTags(x))));
}

/* ---------- checks before sending ---------- */
/** Returns the list of problems: { code, fatal, msg }. `fatal` = do not send. ctx.expect = { country, city } the person chose; ctx.nowIso for the date. */
export function check(post, ctx = {}) {
  const errs = []; const add = (code, fatal, msg) => errs.push({ code, fatal, msg });
  const { place, day, meta, L } = ctx; const html = post.full || '';
  if (ctx.expect && place) {
    if (ctx.expect.country && place.country && ctx.expect.country !== place.country) add('country', true, `country ${place.country} is not the chosen ${ctx.expect.country}`);
    if (ctx.expect.city && place.name && ctx.expect.city !== place.name) add('city', true, `city ${place.name} is not the chosen ${ctx.expect.city}`);
  }
  if (place && place.tz && place.tz !== TZ && meta && meta.updated && !/Asia\/Tashkent|[A-Z][a-z]+\/[A-Z]/.test(html) && false) add('tz', false, 'time zone');
  if (day && ctx.nowIso && (ctx.kind === 'today' || ctx.kind === 'tomorrow')) {
    const z = zoned(ctx.nowIso, (place && place.tz) || TZ); const want = ctx.kind === 'today' ? z.iso : new Date(Date.parse(z.iso + 'T12:00:00Z') + 864e5).toISOString().slice(0, 10);
    if (day.date && z && day.date !== want) add('date', true, `date ${day.date} is not ${want}`);
  }
  if (day) {
    if (has(day.tmax) && has(day.tmin) && day.tmin > day.tmax + 0.5) add('day-night', false, 'night temperature is higher than the day one');
    if (has(day.wind) && has(day.gust) && day.gust < day.wind - 0.5) add('gust', false, 'gusts are weaker than the wind');
    if (has(day.pop) && day.pop === 0 && has(day.mm) && day.mm > 0.2) add('precip', false, 'precipitation amount at a zero chance');
  }
  if (/undefined|null|NaN|&nbsp;|&#x20;|\\n|\\\\/.test(html)) add('leftover', true, 'a technical leftover in the text');
  if (!tagsBalanced(html)) add('html', true, 'the HTML tags are not balanced');
  if (/<blockquote>[\s\S]*<blockquote>/.test(html)) add('nested', true, 'a nested quote');
  if (!/[A-Za-zА-Яа-яЁё0-9]/.test(stripTags(html))) add('empty', true, 'an empty post');
  if (ctx.kind !== 'warning' && /официальн[а-я]* (штормов|предупрежд)|rasmiy ogohlantirish/i.test(html)) add('official', true, 'a model forecast called official');
  if (ctx.warning && !(D.ru.disclaimer && (html.includes(D.ru.disclaimer) || html.includes(D.uz.disclaimer)))) add('disclaimer', true, 'a warning without the disclaimer');
  if (!['photo', 'video', 'map', 'satellite', 'review', 'warning'].includes(ctx.kind) && !(post.conclusion && post.conclusion.length > 8)) add('no-conclusion', false, 'no conclusion');
  const sents = stripTags(html).split(/(?<=[.!?])\s+/).map(s => s.trim().toLowerCase()).filter(s => s.length > 24); if (new Set(sents).size < sents.length) add('repeat', false, 'a sentence is repeated');
  if (['today', 'tomorrow', 'days', 'hourly', 'models'].includes(ctx.kind) && !(meta && (meta.models || []).length)) add('no-source', false, 'no source named');
  return errs;
}
function finish(post, ctx) {
  const errors = check(post, ctx);
  return { ...post, plain: noEmoji(post.full), plainShort: noEmoji(post.short), errors, ok: !errors.some(e => e.fatal) };
}
/** For the bot: the text to send, or null + the reason; the problems are for the log. */
export function safeText(post, L) {
  L = lg(L); if (post && post.ok && post.full) return { text: post.full, errors: post.errors };
  return { text: null, errors: (post && post.errors) || [], fallback: D[L].unavailable };
}

/** The caption under the 15-day video (stage 2). days: the 15 daily objects of the video (date,tmax,tmin,pop,mm,gust); the same numbers as in the video. */
export function days15Caption(place, days, meta, L, opts = {}) {
  L = lg(L); const X = D[L]; const tz = (place && place.tz) || TZ; const list = (days || []).filter(d => d && d.date);
  const nm = place && place.name ? esc(place.name) : '';
  const tmx = list.filter(d => has(d.tmax)), tmn = list.filter(d => has(d.tmin));
  const lo = tmn.length ? Math.min(...tmn.map(d => d.tmin)) : null, hi = tmx.length ? Math.max(...tmx.map(d => d.tmax)) : null;
  const wet = list.filter(d => (has(d.pop) && d.pop >= 40) || (has(d.mm) && d.mm >= 1)).map(d => fDate(d.date, L, false));
  const gusts = list.filter(d => has(d.gust)).map(d => d.gust), gmax = gusts.length ? Math.max(...gusts) : null;
  const first = tmx.slice(0, 5), last = tmx.slice(-5);
  const avg = a => a.reduce((s, d) => s + d.tmax, 0) / a.length, dl = first.length && last.length ? avg(last) - avg(first) : 0;
  const trend = dl >= 2 ? (L === 'ru' ? 'Ожидается потепление' : 'Iliydi') : dl <= -2 ? (L === 'ru' ? 'Ожидается похолодание' : 'Sovuydi') : (L === 'ru' ? 'Температура меняется слабо' : 'Harorat kam o‘zgaradi');
  const wetTxt = wet.length ? (L === 'ru' ? `осадки вероятны ${wet.slice(0, 4).join(', ')}` : `yog‘in ehtimoli: ${wet.slice(0, 4).join(', ')}`) : (L === 'ru' ? 'существенных осадков не ожидается' : 'sezilarli yog‘in kutilmaydi');
  const concl = `${trend}, ${wetTxt}.`;
  const title = `🎬 <b>${L === 'ru' ? 'Прогноз погоды на 15 дней' : '15 kunlik ob-havo prognozi'}${nm ? ` ${DASH} ${nm}` : ''}</b>`;
  const lines = [has(lo) && has(hi) ? `🌡 ${fTrange(lo, hi)}` : '', wet.length ? `🌧 ${L === 'ru' ? 'Наиболее вероятны осадки' : 'Yog‘in ehtimoli yuqori'}: ${wet.slice(0, 4).join(', ')}` : '', has(gmax) ? `💨 ${L === 'ru' ? 'Порывы до' : 'Zarbalar'} ${L === 'ru' ? '' : 'gacha '}${Math.round(gmax)} ${X.ms}`.replace('  ', ' ') : ''].filter(Boolean);
  const note = L === 'ru' ? 'Дни 11–15 — предварительный прогноз: чем дальше срок, тем выше вероятность изменений.' : '11–15-kunlar — dastlabki prognoz: muddat qancha uzoq bo‘lsa, o‘zgarish ehtimoli shuncha yuqori.';
  const full = sanitize([title, quoteP([esc(concl)]), lines.join('\n'), `<i>${esc(note)}</i>`, sourcesLine(meta, L, tz)].filter(Boolean).join('\n\n'));
  const short = sanitize([title, quoteP([esc(concl)]), lines.join('\n'), `<i>${esc(note)}</i>`].filter(Boolean).join('\n\n'));
  return finish({ title: `🎬 15`, short, full, conclusion: concl }, { place, meta, L, kind: 'video', ...opts });
}
