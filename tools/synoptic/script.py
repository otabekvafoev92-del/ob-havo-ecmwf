"""OSMON · Atmosfera tahlili — the script: the scenes and their narration (uz, ru), written from facts.json only, after the analysis.
  python3 tools/synoptic/script.py DATADIR → DATADIR/script.json
Every number said is a number of facts.json; a topic with nothing notable in the data is left out (the polar vortex only when it changes much).
Uzbek numbers are written as words for the voice; the screen shows digits."""
import datetime as dt, json, pathlib, sys

ONES = ['nol', 'bir', 'ikki', 'uch', 'to‘rt', 'besh', 'olti', 'yetti', 'sakkiz', 'to‘qqiz']
TENS2 = {1: 'o‘n', 2: 'yigirma', 3: 'o‘ttiz', 4: 'qirq', 5: 'ellik', 6: 'oltmish', 7: 'yetmish', 8: 'sakson', 9: 'to‘qson'}
def son(n):
    n = int(round(abs(n))); out = []
    th, n = divmod(n, 1000)
    if th: out.append(('' if th == 1 else son(th) + ' ') + 'ming')
    h, n = divmod(n, 100)
    if h: out.append(('' if h == 1 else ONES[h] + ' ') + 'yuz')
    t, o = divmod(n, 10)
    if t or o or not out: out.append(((TENS2[t] + ' ') if t else '') + (ONES[o] if o or not t else ''))
    return ' '.join(x.strip() for x in out if x.strip())
def gacha(w): return w + ('qacha' if w.endswith('q') else 'kacha' if w.endswith('k') else 'gacha')   # sovuq → sovuqqacha, daraja → darajagacha


def deg_uz(t): r = round(t); return 'nol daraja' if r == 0 else f"{son(r)} daraja {'sovuq' if r < 0 else 'iliq'}"
def to_uz(t): r = round(t); return 'nol darajagacha' if r == 0 else f"{'minus ' if r < 0 else ''}{son(r)} darajagacha"
def deg_ru(t): r = round(t); return '0 градусов' if r == 0 else f"{'минус ' if r < 0 else 'плюс '}{abs(r)} {'градус' if abs(r) % 10 == 1 and abs(r) % 100 != 11 else 'градуса' if 2 <= abs(r) % 10 <= 4 and not 12 <= abs(r) % 100 <= 14 else 'градусов'}"
WD_UZ = ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']
WD_RU = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
WD_RU_A = ['понедельник', 'вторник', 'среду', 'четверг', 'пятницу', 'субботу', 'воскресенье']
WD_RU_ACC = ['в понедельник', 'во вторник', 'в среду', 'в четверг', 'в пятницу', 'в субботу', 'в воскресенье']
MON_UZ = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
MON_RU = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
DIR_UZ = ['shimolga', 'shimoli-sharqqa', 'sharqqa', 'janubi-sharqqa', 'janubga', 'janubi-g‘arbga', 'g‘arbga', 'shimoli-g‘arbga']
DIR_RU = ['на север', 'на северо-восток', 'на восток', 'на юго-восток', 'на юг', 'на юго-запад', 'на запад', 'на северо-запад']
FROM_UZ = ['shimoldan', 'shimoli-sharqdan', 'sharqdan', 'janubi-sharqdan', 'janubdan', 'janubi-g‘arbdan', 'g‘arbdan', 'shimoli-g‘arbdan']
FROM_RU = ['с севера', 'с северо-востока', 'с востока', 'с юго-востока', 'с юга', 'с юго-запада', 'с запада', 'с северо-запада']
octant = lambda b: int(((b + 22.5) % 360) // 45)

# where a centre is: boxes (lon0, lon1, lat0, lat1) in priority order; Asia by the owner's five regions (28.12.2026)
WHERE = [((56, 73.2, 37.2, 45.6), 'O‘zbekiston', 'Узбекистаном'), ((46, 87, 40.5, 55.5), 'Qozog‘iston', 'Казахстаном'), ((52.5, 66.7, 35.1, 42.8), 'Turkmaniston', 'Туркменистаном'),
         ((69, 80.3, 39.2, 43.3), 'Qirg‘iziston', 'Кыргызстаном'), ((67.3, 75.2, 36.7, 41.1), 'Tojikiston', 'Таджикистаном'), ((60.5, 75, 29.4, 38.5), 'Afg‘oniston', 'Афганистаном'),
         ((46.5, 50.5, 37, 47), 'Kaspiy dengizi', 'Каспийским морем'), ((44, 63.3, 25, 39.8), 'Eron', 'Ираном'), ((55, 65, 50, 66), 'Ural', 'Уралом'),
         ((65, 110, 50, 72), 'G‘arbiy Sibir' , 'Западной Сибирью'), ((87, 120, 41.5, 52.2), 'Mo‘g‘uliston', 'Монголией'), ((73, 135, 18, 41.5), 'Sharqiy Osiyo', 'Восточной Азией'),
         ((110, 150, 45, 75), 'Sharqiy Sibir', 'Восточной Сибирью'), ((61, 92, 5, 37), 'Janubiy Osiyo', 'Южной Азией'), ((92, 141, -10, 23), 'Janubi-Sharqiy Osiyo', 'Юго-Восточной Азией'),
         ((26, 63, 12, 42), 'G‘arbiy Osiyo', 'Западной Азией'), ((20, 60, 44, 70), 'Sharqiy Yevropa', 'Восточной Европой'), ((0, 150, 66, 90), 'Arktika', 'Арктикой'),
         ((-10, 30, 35, 72), 'Yevropa', 'Европой')]
def where(lon, lat):
    for (a, b, c, d), uz, ru in WHERE:
        if a <= lon <= b and c <= lat <= d: return uz, ru
    return 'Yevrosiyo', 'Евразией'


def main():
    d = pathlib.Path(sys.argv[1]); F = json.load(open(d / 'facts.json'))
    run = dt.datetime.fromisoformat(F['run'].replace('Z', '')); TZ = dt.timedelta(hours=5)
    D = lambda s: (run + dt.timedelta(hours=s) + TZ)
    day = lambda iso: dt.date.fromisoformat(iso)
    W = F.get('week', {}); days = W.get('days') or sorted(F['centres']['Toshkent']['IFS'])[:7]
    d0, d6 = day(days[0]), day(days[-1])
    rng_uz = f"{d0.day}-{MON_UZ[d0.month - 1]} — {d6.day}-{MON_UZ[d6.month - 1]}"; rng_ru = f"{d0.day} {MON_RU[d0.month - 1]} — {d6.day} {MON_RU[d6.month - 1]}"
    S = []
    # 1 · the globe: what shapes the week
    sy = F.get('systems_uz') or []
    main_ = max(sy, key=lambda t: abs(t['p0'] - 1013) - t['near_uz'] / 300) if sy else None
    if main_:
        wu, wr = where(main_['pts'][0]['lon'], main_['pts'][0]['lat'])
        if main_['kind'] == 'H':
            uz1 = f"Kelgusi yetti kunda Markaziy Osiyo ob-havosiga {wu} ustidagi kuchli antisiklon asosiy ta’sir ko‘rsatadi."
            ru1 = f"В ближайшие семь дней погоду Центральной Азии во многом определит мощный антициклон над {wr}."
        else:
            uz1 = f"Kelgusi yetti kunda Markaziy Osiyo ob-havosiga {wu} ustidagi siklon asosiy ta’sir ko‘rsatadi."
            ru1 = f"В ближайшие семь дней погоду Центральной Азии во многом определит циклон над {wr}."
    else:
        uz1 = 'Kelgusi yetti kunda Markaziy Osiyo ustida yirik bosim tizimlari sezilarli kuchaymaydi.'; ru1 = 'В ближайшие семь дней крупные барические системы над Центральной Азией заметно не усилятся.'
    S.append(dict(id='globe', kind='globe', uz="Osmon atmosfera tahlili. Yetti kunlik sinoptik prognoz. " + uz1,
                  ru="Анализ атмосферы Osmon. Синоптический прогноз на семь дней. " + ru1, title_uz='Atmosfera tahlili', title_ru='Анализ атмосферы', period_uz=rng_uz, period_ru=rng_ru))
    # 2 · Eurasia: the pressure systems near Central Asia (tracked)
    lu, lr = [], []
    for t in sy[:3]:
        a, b = t['pts'][0], t['pts'][-1]; wu, wr = where(a['lon'], a['lat']); o = octant(t['dir'])
        moves = t['km'] >= 400
        dp = t['p1'] - t['p0']
        if t['kind'] == 'H':
            fu = 'kuchayadi' if dp >= 3 else 'susayadi' if dp <= -3 else 'deyarli o‘zgarmaydi'; fr = 'усилится' if dp >= 3 else 'ослабнет' if dp <= -3 else 'почти не изменится'
            lu.append(f"{wu} ustida markazida bosim {son(a['p'])} gektopaskal bo‘lgan antisiklon joylashgan" + (f"; u {DIR_UZ[o]} siljiydi va {fu}." if moves else ('; u joyida turadi, kuchi o‘zgarmaydi.' if fu.startswith('deyarli') else f"; u joyida turib {fu}.")))
            lr.append(f"Над {wr} — антициклон с давлением в центре {round(a['p'])} гектопаскалей" + (f"; он смещается {DIR_RU[o]} и {fr}." if moves else ('; он стоит на месте и сохраняет силу.' if fr.startswith('почти') else f"; стоя на месте, он {fr}.")))
        else:
            fu = 'chuqurlashadi' if dp <= -3 else 'to‘ladi' if dp >= 3 else 'deyarli o‘zgarmaydi'; fr = 'углубится' if dp <= -3 else 'заполнится' if dp >= 3 else 'почти не изменится'
            lu.append(f"{wu} ustida markazida bosim {son(a['p'])} gektopaskal bo‘lgan siklon bor" + (f"; u {DIR_UZ[o]} siljiydi va {fu}." if moves else f"; u deyarli siljimaydi va {fu}."))
            lr.append(f"Над {wr} — циклон с давлением в центре {round(a['p'])} гектопаскалей" + (f"; он смещается {DIR_RU[o]} и {fr}." if moves else f"; он почти не смещается и {fr}."))
    if lu: S.append(dict(id='eurasia', kind='msl', uz=' '.join(lu), ru=' '.join(lr), title_uz='Bosim tizimlari', title_ru='Барические системы'))
    # 3 · air masses (850 hPa over Uzbekistan)
    t8 = F['t850_uz']; st = F['steps']; kmin = t8.index(min(t8)); kmax = t8.index(max(t8))
    cd, wd = D(st[kmin]), D(st[kmax]); fo = octant(F['cold850']['from_deg'])
    uz3 = (f"Bir yarim kilometr balandlikda havo harorati O‘zbekiston ustida {WD_UZ[wd.weekday()]} kuni {to_uz(t8[kmax])} ko‘tariladi, "
           f"eng sovuq havo esa {WD_UZ[cd.weekday()]} kuni {FROM_UZ[fo]} kirib keladi, harorat {to_uz(t8[kmin])} pasayadi.")
    ru3 = (f"На высоте около полутора километров воздух над Узбекистаном прогреется {WD_RU_ACC[wd.weekday()]} до {deg_ru(t8[kmax])}, "
           f"а самый холодный воздух придёт {FROM_RU[fo]} {WD_RU_ACC[cd.weekday()]} — до {deg_ru(t8[kmin])}.")
    if kmin < kmax: uz3, ru3 = (uz3.split(', eng sovuq')[0].replace('ko‘tariladi', 'ko‘tariladi') + '.', ru3.split(', а самый')[0] + '.') if abs(t8[kmax] - t8[kmin]) < 3 else (uz3, ru3)
    S.append(dict(id='air', kind='t850', uz=uz3, ru=ru3, title_uz='Havo massalari · 850 gPa', title_ru='Воздушные массы · 850 гПа'))
    # 4 · the upper air: the 500 hPa wave over Central Asia, blocking, the jet
    wv = F['z500_wave_ca']; mean_w = sum(wv) / len(wv)
    jet = [j for j in F['jet_ca'] if j['max']]; jm = max(jet, key=lambda j: j['max']) if jet else None
    blk = max(F['blocking_30_90E']) if F.get('blocking_30_90E') else 0
    uz4 = ('Besh kilometr balandlikda Markaziy Osiyo ustida ' + ('balandlik tizmasi ustunlik qiladi: bu havoning nisbatan quruq va barqaror bo‘lishini anglatadi.' if mean_w > 3 else 'chuqurlik — sovuq havo botig‘i ustunlik qiladi.' if mean_w < -3 else 'havo oqimi asosan g‘arbdan sharqqa yo‘nalgan.'))
    ru4 = ('На высоте пяти километров над Центральной Азией ' + ('преобладает высотный гребень: это более сухая и устойчивая погода.' if mean_w > 3 else 'преобладает высотная ложбина с холодным воздухом.' if mean_w < -3 else 'поток в основном направлен с запада на восток.'))
    if jm:
        jd = D(jm['step']); uz4 += f" Reaktiv oqim {WD_UZ[jd.weekday()]} kuni sekundiga {son(jm['max'])} metrgacha kuchayadi."; ru4 += f" Струйное течение {WD_RU_ACC[jd.weekday()]} усилится до {round(jm['max'])} метров в секунду."
    if blk >= 0.3: uz4 += ' Ural va G‘arbiy Sibir sektorida atmosfera blokirovkasi belgilari bor.'; ru4 += ' В секторе Урала и Западной Сибири есть признаки атмосферного блокирования.'
    S.append(dict(id='upper', kind='jet', uz=uz4, ru=ru4, title_uz='Yuqori qatlamlar · 500 va 250 gPa', title_ru='Верхние слои · 500 и 250 гПа'))
    # 5 · the polar vortex — only when it changes much
    V = F.get('vortex')
    if V and (V['reversal'] or abs(V['end'] - V['start']) >= 12):
        if V['reversal']:
            uz5 = 'Stratosferada qutb girdobi keskin zaiflashadi: oltmishinchi parallelda shamol yo‘nalishini o‘zgartiradi. Bu Markaziy Osiyoda sovuqni albatta anglatmaydi, ta’siri bir necha hafta ichida aniqlanadi.'
            ru5 = 'В стратосфере полярный вихрь резко ослабевает: на шестидесятой параллели ветер меняет направление. Это не обязательно означает морозы в Центральной Азии — последствия проявляются в течение нескольких недель.'
        else:
            up = V['end'] > V['start']
            uz5 = f"Stratosferada qutb girdobi {'kuchayadi' if up else 'zaiflashadi'}: oltmishinchi parallelda g‘arbiy shamol sekundiga {son(V['start'])} metrdan {son(V['end'])} metrgacha {'kuchayadi' if up else 'pasayadi'}."
            ru5 = f"В стратосфере полярный вихрь {'усиливается' if up else 'ослабевает'}: западный ветер на шестидесятой параллели меняется с {round(V['start'])} до {round(V['end'])} метров в секунду."
        S.append(dict(id='vortex', kind='vortex', uz=uz5, ru=ru5, title_uz='Qutb girdobi · 10 gPa', title_ru='Полярный вихрь · 10 гПа'))
    # 6 · Uzbekistan
    E = (F.get('ens') or {}).get('centres', {}); tk = E.get('Toshkent', {}); I = F['centres']['Toshkent']['IFS']
    ok = lambda v: v is not None and v == v
    def hl(dd):   # the ensemble median when it is there and complete, else the IFS run's own values
        if dd in tk and ok(tk[dd]['hi'][1]) and ok(tk[dd]['lo'][1]): return tk[dd]['hi'][1], tk[dd]['lo'][1]
        return (I[dd]['hi'], I[dd]['lo']) if dd in I else (None, None)
    h0, l0 = hl(days[0])
    feel_uz = lambda t: 'sovuq' if t <= 5 else 'salqin' if t <= 15 else 'iliq'; feel_ru = lambda t: 'холодно' if t <= 5 else 'прохладно' if t <= 15 else 'тепло'
    uz6 = f"Bugun O‘zbekistonda havo {feel_uz(h0)}: Toshkentda kunduzi {deg_uz(h0)}, kechasi {deg_uz(l0)}." if h0 is not None else 'Bugun O‘zbekistonda:'
    ru6 = f"Сегодня в Узбекистане {feel_ru(h0)}: в Ташкенте днём {deg_ru(h0)}, ночью {deg_ru(l0)}." if h0 is not None else 'Сегодня в Узбекистане:'
    if W:
        cw, ww = day(W['coldest']), day(W['warmest'])
        uz6 += f" Haftaning eng sovuq kechasi {WD_UZ[cw.weekday()]} kuni, eng iliq kunduzi {WD_UZ[ww.weekday()]} kuni kutiladi."
        ru6 += f" Самая холодная ночь недели ожидается {WD_RU_ACC[cw.weekday()]}, самый тёплый день — {WD_RU_ACC[ww.weekday()]}."
        wet = [w for w in W['wet'] if w['places']]
        if wet:
            w0 = wet[0]; wdd = day(w0['day']); pl = w0['places'][:3]
            uz6 += f" Yog‘ingarchilik ehtimoli {WD_UZ[wdd.weekday()]} kuni {', '.join(p + 'da' for p in pl)} yuqori."; ru6 += f" {WD_RU_ACC[wdd.weekday()].capitalize()} высока вероятность осадков: {', '.join(pl)}."
        else: uz6 += ' Hafta davomida sezilarli yog‘ingarchilik kutilmaydi.'; ru6 += ' Существенных осадков в течение недели не ожидается.'
    # the days in Tashkent, then the west and the south (every number from the ensemble median or, where it has no day, the IFS run)
    def hl_c(c, dd):
        e = E.get(c, {}); i = F['centres'].get(c, {}).get('IFS', {})
        if dd in e and ok(e[dd]['hi'][1]) and ok(e[dd]['lo'][1]): return e[dd]['hi'][1], e[dd]['lo'][1]
        return (i[dd]['hi'], i[dd]['lo']) if dd in i else (None, None)
    seq = [(day(dd), hl_c('Toshkent', dd)[0]) for dd in days[1:]]
    seq = [(d_, h) for d_, h in seq if h is not None]
    if seq:
        uz6 += ' Toshkentda kunduzgi harorat: ' + ', '.join(f"{WD_UZ[d_.weekday()]} {deg_uz(h)}" for d_, h in seq) + '.'
        ru6 += ' Днём в Ташкенте: ' + ', '.join(f"{WD_RU_ACC[d_.weekday()]} {deg_ru(h)}" for d_, h in seq) + '.'
    west = [hl_c(c, dd)[1] for c in ('Nukus', 'Urganch') for dd in days if hl_c(c, dd)[1] is not None]
    south = [hl_c(c, dd)[0] for c in ('Termiz', 'Qarshi') for dd in days if hl_c(c, dd)[0] is not None]
    if west: uz6 += f" G‘arbda, Nukus va Urganchda, kechalari harorat {gacha(deg_uz(min(west)))} pasayadi."; ru6 += f" На западе, в Нукусе и Ургенче, ночью до {deg_ru(min(west))}."
    if south: uz6 += f" Janubda, Termiz va Qarshida, kunduzi {gacha(deg_uz(max(south)))} isiydi."; ru6 += f" На юге, в Термезе и Карши, днём до {deg_ru(max(south))}."
    S.append(dict(id='uz', kind='uz', uz=uz6, ru=ru6, title_uz='O‘zbekiston · hafta', title_ru='Узбекистан · неделя'))
    # 7 · the models: agreement (not a probability), the ensemble range, the change since yesterday
    ag = F.get('agreement_tashkent', []); good = [a for a in ag if a['spread'] <= 2]; bad = [a for a in ag if a['spread'] > 3]
    uz7 = 'ECMWF IFS, AIFS va GFS modellari Toshkent uchun kunduzgi haroratda ' + ('hafta boshida bir-biriga yaqin.' if len(good) >= 3 else 'sezilarli farq qiladi.')
    ru7 = 'Модели ECMWF IFS, AIFS и GFS по дневной температуре в Ташкенте ' + ('в начале недели близки друг к другу.' if len(good) >= 3 else 'заметно расходятся.')
    if bad: bd = day(bad[0]['day']); uz7 += f" {WD_UZ[bd.weekday()].capitalize()} kunidan farq {son(bad[0]['spread'])} darajagacha ortadi."; ru7 += f" С {bd.day} {MON_RU[bd.month - 1]} расхождение растёт до {round(bad[0]['spread'])} градусов."
    if tk and days[-1] in tk:
        q = tk[days[-1]]['hi']; ld = day(days[-1])
        uz7 += f" Ansambl bo‘yicha {WD_UZ[ld.weekday()]} kuni Toshkentda kunduzgi harorat {deg_uz(q[0])}dan {deg_uz(q[2])}gacha bo‘lishi mumkin."
        ru7 += f" По ансамблю ECMWF {WD_RU_ACC[ld.weekday()]} дневная температура в Ташкенте — от {deg_ru(q[0])} до {deg_ru(q[2])}."
    ch = [c for c in F.get('change_tashkent', []) if abs(c['d']) >= 2]
    if ch:
        c = max(ch, key=lambda c: abs(c['d'])); cdd = day(c['day'])
        uz7 += f" Kechagi hisobga nisbatan {WD_UZ[cdd.weekday()]} kuni uchun prognoz {son(c['d'])} darajaga {'iliqroq' if c['d'] > 0 else 'sovuqroq'}."
        ru7 += f" По сравнению со вчерашним расчётом прогноз на {WD_RU_A[cdd.weekday()]} стал {'теплее' if c['d'] > 0 else 'холоднее'} на {abs(round(c['d']))} {'градус' if abs(round(c['d'])) % 10 == 1 else 'градуса' if 2 <= abs(round(c['d'])) % 10 <= 4 else 'градусов'}."
    S.append(dict(id='models', kind='models', uz=uz7, ru=ru7, title_uz='Modellar taqqoslash', title_ru='Сравнение моделей'))
    # 8 · the week
    if W:
        cw, ww = day(W['coldest']), day(W['warmest'])
        uz8 = f"Xulosa: eng sovuq kun — {WD_UZ[cw.weekday()]}, eng iliq kun — {WD_UZ[ww.weekday()]}. Prognoz ishonchliligi hafta oxiriga borib pasayadi."
        ru8 = f"Итог: самый холодный день — {WD_RU[cw.weekday()]}, самый тёплый — {WD_RU[ww.weekday()]}. К концу недели надёжность прогноза снижается."
        S.append(dict(id='end', kind='end', uz=uz8, ru=ru8, title_uz='Hafta xulosasi', title_ru='Итоги недели'))
    json.dump(dict(run=F['run'], period_uz=rng_uz, period_ru=rng_ru, days=days, scenes=S), open(d / 'script.json', 'w'), ensure_ascii=False, indent=1)
    for s in S: print(s['id'], '|', s['uz']); print('   ', s['ru'])


if __name__ == '__main__':
    main()
