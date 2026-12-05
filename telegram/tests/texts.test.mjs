import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../texts.js';

const tash = { name: 'Ташкент', country: 'Узбекистан', tz: 'Asia/Tashkent' };
const tashUz = { name: 'Toshkent', country: 'O‘zbekiston', tz: 'Asia/Tashkent' };
const META = { updated: '2026-12-06T03:30:00Z', models: ['ECMWF', 'GFS', 'ICON'], confidence: 'high' };   // 03:30 UTC = 08:30 Tashkent
const NOW = '2026-12-06T04:00:00Z';
const base = { date: '2026-12-06', tmax: 15, tmaxLow: 12, tmin: 5, tminHigh: 7, kind: 'part', pop: 20, mm: 0.3, wind: 4, windRange: [3, 5], gust: 8, dir: 45, press: 1018, hum: 62, feels: [11, 13], sunrise: '07:31', sunset: '16:54' };
const day = (o = {}) => ({ ...base, ...o });
const bad = s => /undefined|null|NaN|&nbsp;|&#x20;|\\n|\\\\/.test(s);
const lines = s => s.replace(/<[^>]+>/g, '').split('\n');
const opt = { nowIso: NOW };

test('today, clear: structure, quote, numbers written as given', () => {
  const p = T.todayPost(tash, day({ kind: 'clear', pop: 0, mm: 0, gust: 3, wind: 3, windRange: [2, 4] }), META, 'ru', opt);
  assert.ok(p.ok, JSON.stringify(p.errors));
  assert.match(p.full, /<b>Погода сегодня — Ташкент, Узбекистан<\/b>|<b>Погода сегодня — Ташкент<\/b>/);
  assert.match(p.full, /<blockquote>[\s\S]*Днём: \+12…\+15 °C, ясно[\s\S]*Ночью: \+5…\+7 °C[\s\S]*<\/blockquote>/);
  assert.match(p.full, /Осадки: без осадков/);
  assert.match(p.full, /Давление: 1018 гПа/);
  assert.match(p.full, /Восход: 07:31/); assert.match(p.full, /Закат: 16:54/);
  assert.match(p.full, /Обновлено: 08:30, Asia\/Tashkent/);        // the city's zone, not UTC
  assert.match(p.full, /Модели: ECMWF, GFS и ICON/);
  assert.ok(!/Порывы/.test(p.full), 'gusts hidden when not above the wind by a full m/s');
  assert.equal((p.full.match(/<blockquote>/g) || []).length, 1, 'the whole post is not one quote');
  assert.ok(!bad(p.full));
});
test('today, uzbek: natural words, not a translation of the russian one', () => {
  const p = T.todayPost(tashUz, day({ kind: 'rain', pop: 70, mm: 4.2 }), META, 'uz', opt);
  assert.ok(p.ok, JSON.stringify(p.errors));
  for (const w of ['Bugungi ob-havo', 'Kunduzi', 'Kechasi', 'Yog‘in', 'Shamol', 'Atmosfera bosimi', 'Namlik', 'yomg‘ir', 'Qisqa xulosa', 'Modellar'])
    assert.ok(p.full.includes(w), 'missing ' + w);
  assert.ok(!/[А-Яа-яЁё]/.test(p.full), 'no Cyrillic inside the Uzbek text');
  assert.match(p.full, /Yangilangan: 08:30, Asia\/Tashkent/);
});
test('tomorrow: the title and the date', () => {
  const p = T.tomorrowPost(tash, day({ date: '2026-12-07' }), META, 'ru', opt);
  assert.match(p.full, /Погода завтра/); assert.match(p.full, /7 декабря, понедельник/); assert.ok(p.ok, JSON.stringify(p.errors));
});
test('rain: chance and amount; conclusion mentions an umbrella', () => {
  const p = T.todayPost(tash, day({ kind: 'rain', pop: 80, mm: 6.34 }), META, 'ru', opt);
  assert.match(p.full, /вероятность 80%, до 6,3 мм/); assert.match(p.conclusion, /зонт/);
});
test('snow: slippery roads', () => { const p = T.todayPost(tash, day({ kind: 'snow', tmax: -2, tmin: -8, tmaxLow: -4, tminHigh: -6 }), META, 'ru', opt); assert.match(p.full, /−2/); assert.ok(!p.full.includes('-2'), 'a real minus, not a hyphen'); assert.match(p.conclusion, /скользк/); });
test('thunderstorm', () => { const p = T.todayPost(tash, day({ kind: 'storm' }), META, 'ru', opt); assert.match(p.conclusion, /гроз/); assert.match(p.full, /⛈/); });
test('strong wind: the gusts are shown and advice given', () => { const p = T.todayPost(tash, day({ wind: 11, windRange: [9, 12], gust: 19 }), META, 'ru', opt); assert.match(p.full, /Порывы: до 19 м\/с/); assert.match(p.conclusion, /ветер/i); });
test('fog', () => { const p = T.todayPost(tash, day({ kind: 'fog', vis: 0.4 }), META, 'ru', opt); assert.match(p.full, /Видимость: 0 км|Видимость: 1 км/); assert.match(p.conclusion, /туман/); });
test('heat', () => { const p = T.todayPost(tash, day({ tmax: 41, tmaxLow: 38, tmin: 24, tminHigh: 26, kind: 'clear' }), META, 'ru', opt); assert.match(p.conclusion, /жарко/); });
test('frost', () => { const p = T.todayPost(tash, day({ tmax: -9, tmaxLow: -12, tmin: -18, tminHigh: -15, kind: 'clear' }), META, 'ru', opt); assert.match(p.conclusion, /мороз/); assert.match(p.full, /−12…−9/); });
test('dust storm', () => { const p = T.todayPost(tash, day({ kind: 'dust' }), META, 'ru', opt); assert.match(p.full, /пыльная буря/); assert.match(p.conclusion, /пыль/); });
test('missing parameters: lines vanish, nothing invented', () => {
  const p = T.todayPost(tash, { date: '2026-12-06', tmax: 10, tmin: 2, kind: 'cloud' }, { models: ['GFS'] }, 'ru', opt);
  assert.ok(!bad(p.full)); assert.ok(!/Ветер|Порывы|Давление|Влажность|Восход|Осадки/.test(p.full)); assert.ok(!/Обновлено/.test(p.full)); assert.match(p.full, /Модели: GFS/);
  const empty = T.todayPost(tash, { date: '2026-12-06' }, {}, 'uz', opt); assert.ok(!bad(empty.full));
});
test('models disagree: the calm sentence and the lower confidence', () => {
  const p = T.modelsPost(tash, [{ name: 'ECMWF', t: 14, pop: 5 }, { name: 'GFS', t: 13, pop: 60 }, { name: 'ICON', t: 15, pop: 70 }, { name: 'AIFS', t: 14, pop: 10 }], META, 'ru');
  assert.match(p.full, /расходятся/); assert.match(p.full, /Уверенность прогноза: (средняя|низкая)/); assert.ok(p.ok, JSON.stringify(p.errors));
  const q = T.modelsPost(tash, [{ name: 'ECMWF', t: 14, pop: 5 }, { name: 'GFS', t: 13, pop: 5 }, { name: 'ICON', t: 15, pop: 8 }], META, 'ru'); assert.match(q.full, /Уверенность прогноза: высокая/);
  const u = T.modelsPost(tashUz, [{ name: 'ECMWF', t: 14, pop: 5 }, { name: 'GFS', t: 20, pop: 70 }], META, 'uz'); assert.match(u.full, /farq/);
});
test('divergence flag adds the standard warning', () => { const p = T.todayPost(tash, day(), { ...META, diverge: true }, 'ru', opt); assert.match(p.full, /Модели расходятся — прогноз может измениться\./); });
test('warning: disclaimer always; one model alone is not published; unknown type is not published', () => {
  const w = T.warningPost(tash, { type: 'wind', text: 'По расчётам нескольких моделей возможны порывы до 15–20 м/с.', period: '14:00–20:00', area: 'Ташкентская область', confidence: 'mid', confirm: 3, of: 4 }, META, 'ru', opt);
  assert.ok(w.ok, JSON.stringify(w.errors)); assert.match(w.full, /Возможное усиление ветра/); assert.match(w.full, /Проверяйте официальные сообщения Узгидромета/); assert.match(w.full, /<blockquote>/); assert.ok(!/официальн[а-я]* предупреждение/i.test(w.full.replace(/Проверяйте официальные сообщения/, '')));
  const one = T.warningPost(tash, { type: 'storm', confirm: 1, of: 4 }, META, 'ru'); assert.ok(one.skipped);
  assert.ok(T.warningPost(tash, { type: 'meteor' }, META, 'ru').skipped);
  const uz = T.warningPost(tashUz, { type: 'heat', confirm: 2, of: 3 }, META, 'uz'); assert.match(uz.full, /O‘zgidromet/);
});
test('photo without an author or a place: nothing invented', () => {
  const p = T.photoCaption({ what: 'Снег на перевале.', title: 'Снег в горах', when: '2026-12-06' }, META, 'ru', NOW);
  assert.match(p.full, /Точное место съёмки уточняется/); assert.match(p.full, /Автор не указан/); assert.ok(!/Архив/.test(p.full));
  const uz = T.photoCaption({ what: 'Tog‘da qor.' }, META, 'uz', NOW); assert.match(uz.full, /Muallif ko‘rsatilmagan/); assert.match(uz.full, /aniqlanmoqda/);
});
test('video with an unknown date and an archive video', () => {
  const unknown = T.videoCaption({ what: 'На видео виден снегопад.', place: 'Амирсой' }, META, 'ru', NOW);
  assert.match(unknown.full, /Сегодня, время уточняется/); assert.match(unknown.full, /источник уточняется/); assert.ok(!/прямой эфир/i.test(unknown.full));
  const old = T.videoCaption({ what: 'На записи сильный дождь.', when: '2026-11-20', place: 'Самарканд', author: 'Иван' }, META, 'ru', NOW);
  assert.match(old.full, /Архивное видео/); assert.match(old.full, /20 ноября/);
  const oldUz = T.videoCaption({ what: 'Videoda kuchli yomg‘ir.', when: '2026-11-20' }, META, 'uz', NOW); assert.match(oldUz.full, /Arxiv video/);
  assert.match(unknown.full, /Прогноз: ECMWF, GFS и ICON/); assert.ok(!/Обновлено/.test(unknown.full), 'a video caption has no forecast update time');
});
test('map and satellite captions carry the required parts', () => {
  const m = T.mapCaption({ emoji: '🌧', title: 'Прогноз осадков', text: 'Наиболее высокая вероятность осадков — в районах, указанных на карте.', period: 'с 18:00 6 декабря до 06:00 7 декабря', model: 'ECMWF', run: '12:00 UTC', units: 'мм за 6 часов', legend: 'синий — дождь, сиреневый — снег' }, META, 'ru');
  for (const w of ['Период:', 'Модель: ECMWF', 'Запуск модели: 12:00 UTC', 'Единицы:', 'Цвета:', 'могут измениться']) assert.ok(m.full.includes(w), 'map: ' + w);
  const s = T.satelliteCaption({ text: 'Облачность смещается на восток.', source: 'NASA GIBS', time: '14:00' }, META, 'ru');
  assert.match(s.full, /Снимок: NASA GIBS/); assert.match(s.full, /14:00, Asia\/Tashkent/); assert.match(s.full, /нельзя судить об осадках/);
});
test('7, 10 and 15 days: order, confidence notes, no false precision', () => {
  const days = Array.from({ length: 15 }, (_, i) => ({ date: new Date(Date.UTC(2026, 11, 6 + i, 12)).toISOString().slice(0, 10), tmax: 10 + i * 0.4, tmin: 2 + i * 0.2, kind: i % 4 ? 'part' : 'rain', pop: i % 4 ? 10 : 60, gust: 6 }));
  const p15 = T.daysPost(tash, days, META, 'ru', 15); const dl = lines(p15.full);
  const idx = days.slice(0, 15).map(d => dl.findIndex(l => l.includes(T.fDateShort(d.date, 'ru')))); assert.ok(idx.every(i => i > 0)); assert.deepEqual(idx, [...idx].sort((a, b) => a - b));
  assert.match(p15.full, /Дни 11–15|11–15/); assert.match(p15.full, /предварительный/); assert.ok(p15.ok, JSON.stringify(p15.errors));
  const p7 = T.daysPost(tash, days, META, 'ru', 7); assert.equal(lines(p7.full).filter(l => /^[^\s]+ (вс|пн|вт|ср|чт|пт|сб),/.test(l)).length, 7);
  const uz = T.daysPost(tashUz, days, META, 'uz', 10); assert.match(uz.full, /Dush|Yak|Sesh|Chor|Pay|Jum|Shan/);
});
test('hourly: lines, not a table', () => {
  const hours = Array.from({ length: 24 }, (_, i) => ({ time: String(i).padStart(2, '0') + ':00', t: 5 + Math.sin(i / 4) * 5, kind: 'part', pop: i > 16 ? 55 : 5, wind: 3 }));
  const p = T.hourlyPost(tash, '2026-12-06', hours, META, 'ru'); assert.ok(p.ok, JSON.stringify(p.errors)); assert.ok(!/<pre>|\|/.test(p.full)); assert.match(p.conclusion, /зонт/);
});
test('weekly review', () => {
  const r = T.reviewPost({ place: 'Узбекистан', summary: 'Неделя оказалась теплее нормы на 2–4 °C.', temp: 'Средняя температура была выше нормы.', precip: 'Больше всего осадков — в Ташкентской области.', verdict: 'Неделя была тёплой, осадки распределились неравномерно.', period: '1–7 декабря 2026 года', norm: '1991–2020 годы', sources: ['ECMWF', 'станции Узгидромета'] }, 'ru');
  assert.match(r.full, /Итоги недели/); assert.match(r.full, /Климатическая норма: 1991–2020 годы/); assert.ok(r.ok, JSON.stringify(r.errors));
});
test('Telegram HTML: the quote, balanced tags, special characters escaped', () => {
  const p = T.photoCaption({ title: 'Дождь <b>&</b> ветер', what: 'Ливень 5 > 3 мм & гроза <script>', place: 'А&Б' }, META, 'ru', NOW);
  assert.ok(T.tagsBalanced(p.full)); assert.ok(!/<script>/.test(p.full)); assert.match(p.full, /&lt;script&gt;/); assert.match(p.full, /5 &gt; 3/); assert.match(p.full, /А&amp;Б/); assert.match(p.full, /<blockquote>/);
  assert.ok(!/<blockquote>[\s\S]*<blockquote>/.test(p.full), 'no nested quotes');
  assert.equal(T.sanitize('a&nbsp;b\\nc &#x20; undefined NaN null\\\\'), 'a b\nc');
  assert.equal(T.tagsBalanced('<b>x</i>'), false); assert.equal(T.tagsBalanced('<blockquote><b>x</b></blockquote>'), true);
});
test('long caption is split: short + "Details — below" and the full post next', () => {
  const longWhat = 'Очень длинное описание явления. '.repeat(60);
  const p = T.photoCaption({ title: 'Снег', what: longWhat, place: 'Амирсой', author: 'A' }, META, 'ru', NOW);
  const d = T.deliver(p, 'ru'); assert.ok(T.plainLen(d.caption) <= 1024, String(T.plainLen(d.caption))); assert.match(d.caption, /Подробности — ниже/); assert.ok(d.rest.length >= 1); assert.ok(d.rest.every(x => T.plainLen(x) <= 4096 && T.tagsBalanced(x)));
  assert.ok(T.tagsBalanced(d.caption));
  const uz = T.deliver(T.photoCaption({ what: 'Uzun matn. '.repeat(200) }, META, 'uz', NOW), 'uz'); assert.match(uz.caption, /Batafsil — pastda/); assert.ok(T.plainLen(uz.caption) <= 1024);
  const short = T.deliver(T.todayPost(tash, day(), META, 'ru', opt), 'ru'); assert.equal(short.rest.length, 0);
});
test('a plain version without emoji for official publication', () => {
  const p = T.todayPost(tash, day(), META, 'ru', opt); assert.ok(p.plain.length > 50); assert.ok(!/[\u{1F300}-\u{1FAFF}]/u.test(p.plain)); assert.match(p.plain, /Днём: \+12…\+15/);
});
test('checks: a wrong city or country, an old date, leftovers, an official-warning claim', () => {
  const dubai = { name: 'Дубай', country: 'ОАЭ', tz: 'Asia/Dubai' };
  const wrong = T.todayPost(dubai, day(), META, 'ru', { nowIso: NOW, expect: { country: 'Узбекистан', city: 'Ташкент' } });
  assert.equal(wrong.ok, false); assert.ok(wrong.errors.some(e => e.code === 'country' && e.fatal)); assert.equal(T.safeText(wrong, 'ru').text, null);
  const right = T.todayPost(tash, day(), META, 'ru', { nowIso: NOW, expect: { country: 'Узбекистан', city: 'Ташкент' } }); assert.ok(right.ok);
  const sw = T.todayPost(tash, day(), META, 'ru', { nowIso: NOW, expect: { country: 'Узбекистан', city: 'Самарканд' } }); assert.ok(sw.errors.some(e => e.code === 'city'));   // changing the city before pressing "Today"
  const old = T.todayPost(tash, day({ date: '2026-12-04' }), META, 'ru', opt); assert.ok(old.errors.some(e => e.code === 'date' && e.fatal));
  const gust = T.todayPost(tash, day({ wind: 9, gust: 4 }), META, 'ru', opt); assert.ok(gust.errors.some(e => e.code === 'gust'));
  const zero = T.todayPost(tash, day({ pop: 0, mm: 3 }), META, 'ru', opt); assert.ok(zero.errors.some(e => e.code === 'precip'));
  const dn = T.todayPost(tash, day({ tmax: 3, tmaxLow: 2, tmin: 9, tminHigh: 10 }), META, 'ru', opt); assert.ok(dn.errors.some(e => e.code === 'day-night'));
  assert.ok(T.check({ full: 'Погода undefined, NaN', conclusion: 'x' }, { kind: 'x' }).some(e => e.code === 'leftover'));
  assert.ok(T.check({ full: '<b>x', conclusion: 'abcdefghij' }, { kind: 'x' }).some(e => e.code === 'html'));
  assert.ok(T.check({ full: '<blockquote>a<blockquote>b</blockquote></blockquote>', conclusion: 'abcdefghij' }, { kind: 'x' }).some(e => e.code === 'nested'));
  assert.ok(T.check({ full: 'Официальное штормовое предупреждение', conclusion: 'abcdefghij' }, { kind: 'today' }).some(e => e.code === 'official'));
  assert.ok(T.check({ full: 'Один и тот же длинный повторяющийся текст. Один и тот же длинный повторяющийся текст.', conclusion: 'abcdefghij' }, { kind: 'x' }).some(e => e.code === 'repeat'));
});
test('time zones: the source in another zone is shown in the city zone; formats of numbers', () => {
  assert.equal(T.fUpdated('2026-12-06T22:30:00Z', 'Asia/Tashkent'), '07.12.2026, 03:30');   // crossing midnight
  assert.equal(T.fUpdated('2026-12-06T03:30:00Z', 'Asia/Dubai'), '06.12.2026, 07:30');
  assert.equal(T.fT(-0.4), '0'); assert.equal(T.fT(-7.2), '−7'); assert.equal(T.fT(12.5), '+13'); assert.equal(T.fT(NaN), ''); assert.equal(T.fT(undefined), '');
  assert.equal(T.fTrange(15, 12), '+12…+15 °C'); assert.equal(T.fTrange(5, 5), '+5 °C');
  assert.equal(T.fDate('2026-12-06', 'ru'), '6 декабря, воскресенье'); assert.equal(T.fDate('2026-12-06', 'uz'), '6 dekabr, yakshanba');
});
test('two cities with one name in different countries keep their country', () => {
  const a = T.todayPost({ name: 'Самарканд', country: 'Узбекистан' }, day(), META, 'ru', opt), b = T.todayPost({ name: 'Самарканд', country: 'Украина' }, day(), META, 'ru', opt);
  assert.match(a.full, /Самарканд, Узбекистан/); assert.match(b.full, /Самарканд, Украина/);
});
test('a very long place name does not break the post', () => {
  const p = T.todayPost({ name: 'Городское поселение с очень длинным названием '.repeat(4), country: 'Узбекистан' }, day(), META, 'ru', opt); assert.ok(T.tagsBalanced(p.full)); assert.ok(p.ok);
});

/* ---------- stage 2: the caption of the 15-day video ---------- */
const d15 = Array.from({ length: 15 }, (_, i) => ({ date: `2026-12-${String(6 + i).padStart(2, '0')}`, tmax: 6 + (i > 9 ? -4 : 0), tmin: -2 - (i > 9 ? 3 : 0), pop: i === 3 || i === 7 ? 70 : 10, mm: i === 3 ? 4 : 0, gust: 8 + i }));
test('days15Caption ru: title, conclusion, ranges, note on days 11–15, update time, no junk', () => {
  const p = T.days15Caption(tash, d15, META, 'ru', opt);
  assert.ok(p.ok, JSON.stringify(p.errors));
  assert.match(p.full, /🎬 <b>Прогноз погоды на 15 дней — Ташкент<\/b>/);
  assert.match(p.full, /<blockquote>[\s\S]*Ожидается похолодание[\s\S]*<\/blockquote>/);
  assert.match(p.full, /🌡 −5…\+6\s°C/); assert.match(p.full, /🌧[\s\S]*9 декабря/); assert.match(p.full, /💨 Порывы до 22 м\/с/);
  assert.match(p.full, /Дни 11–15 — предварительный прогноз/); assert.match(p.full, /Обновлено/); assert.match(p.full, /Модели: ECMWF/);
  assert.ok(!bad(p.full), p.full); assert.ok(T.plainLen(p.full) <= T.CAPTION_LIMIT);
});
test('days15Caption uz and missing values', () => {
  const p = T.days15Caption(tashUz, d15, META, 'uz', opt);
  assert.ok(p.ok); assert.match(p.full, /15 kunlik ob-havo prognozi — Toshkent/); assert.match(p.full, /11–15-kunlar — dastlabki prognoz/); assert.ok(!bad(p.full));
  const q = T.days15Caption(tash, d15.map(d => ({ date: d.date })), META, 'ru', opt);
  assert.ok(!bad(q.full)); assert.ok(!/🌡|💨|🌧/.test(q.full));
});
