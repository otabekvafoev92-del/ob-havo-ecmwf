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
def deg_ru_g(t): r = round(t); return '0 градусов' if r == 0 else f"{'минус ' if r < 0 else 'плюс '}{abs(r)} {'градуса' if abs(r) % 10 == 1 and abs(r) % 100 != 11 else 'градусов'}"   # after «до», «от»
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


RU_PL = {'Toshkent': 'Ташкент', 'Nukus': 'Нукус', 'Urganch': 'Ургенч', 'Buxoro': 'Бухара', 'Navoiy': 'Навои', 'Qarshi': 'Карши', 'Termiz': 'Термез', 'Samarqand': 'Самарканд',
         'Jizzax': 'Джизак', 'Guliston': 'Гулистан', 'Nurafshon': 'Нурафшан', 'Namangan': 'Наманган', 'Andijon': 'Андижан', 'Farg‘ona': 'Фергана'}
RU_LOC = {'Toshkent': 'Ташкенте', 'Nukus': 'Нукусе', 'Urganch': 'Ургенче', 'Buxoro': 'Бухаре', 'Navoiy': 'Навои', 'Qarshi': 'Карши', 'Termiz': 'Термезе', 'Samarqand': 'Самарканде',
          'Jizzax': 'Джизаке', 'Guliston': 'Гулистане', 'Nurafshon': 'Нурафшане', 'Namangan': 'Намангане', 'Andijon': 'Андижане', 'Farg‘ona': 'Фергане'}
GR = lambda n: 'градус' if n % 10 == 1 and n % 100 != 11 else 'градуса' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'градусов'


def main():
    """the scenes in the order of the film; each narration explains the process on the screen (what, why, what it means for Uzbekistan)"""
    d = pathlib.Path(sys.argv[1]); F = json.load(open(d / 'facts.json'))
    run = dt.datetime.fromisoformat(F['run'].replace('Z', '')); TZ = dt.timedelta(hours=5)
    D = lambda s: (run + dt.timedelta(hours=s) + TZ)
    day = lambda iso: dt.date.fromisoformat(iso)
    W = F.get('week', {}); days = W.get('days') or sorted(F['centres']['Toshkent']['IFS'])[:7]
    d0, d6 = day(days[0]), day(days[-1])
    rng_uz = f"{d0.day}-{MON_UZ[d0.month - 1]} — {d6.day}-{MON_UZ[d6.month - 1]}"; rng_ru = f"{d0.day} {MON_RU[d0.month - 1]} — {d6.day} {MON_RU[d6.month - 1]}"
    S = []
    sy = F.get('systems_uz') or []
    near = [t for t in sy if t['near_uz'] < 1200]; hi_near = next((t for t in near if t['kind'] == 'H'), None); lo_near = next((t for t in near if t['kind'] == 'L'), None)
    # 1 · the globe: the processes that shape the week
    main_ = max(sy, key=lambda t: abs(t['p0'] - 1013) - t['near_uz'] / 300) if sy else None
    if main_:
        wu, wr = where(main_['pts'][0]['lon'], main_['pts'][0]['lat'])
        if main_['kind'] == 'H':
            uz1 = f"Bugun O‘zbekistonda ob-havo sharoitini belgilovchi asosiy atmosfera jarayoni — {wu} ustidagi kuchli antisiklon. U sovuq va quruq havoni ushlab turadi."
            ru1 = f"Главный процесс, определяющий погоду в Узбекистане, — мощный антициклон над {wr}. Он удерживает холодный и сухой воздух."
        else:
            uz1 = f"Bugun O‘zbekistonda ob-havo sharoitini belgilovchi asosiy atmosfera jarayoni — {wu} ustidagi siklon. U bulut va yog‘ingarchilik olib kelishi mumkin."
            ru1 = f"Главный процесс, определяющий погоду в Узбекистане, — циклон над {wr}. Он может принести облачность и осадки."
    else:
        uz1 = 'Bugun O‘zbekistonda ob-havo sharoitini belgilovchi yirik bosim tizimlari sust: havo almashinuvi sekin.'; ru1 = 'Крупные барические системы около Узбекистана слабые: смена воздушных масс идёт медленно.'
    S.append(dict(id='globe', kind='globe', uz=uz1, ru=ru1, title_uz='Atmosfera tahlili · 7 kun', title_ru='Анализ атмосферы · 7 дней'))
    # 2 · the pressure systems (tracked) and what they do
    lu, lr = [], []
    for t in sy[:3]:
        a, b = t['pts'][0], t['pts'][-1]; wu, wr = where(a['lon'], a['lat']); o = octant(t['dir']); moves = t['km'] >= 400; dp = t['p1'] - t['p0']
        if t['kind'] == 'H':
            fu = 'kuchayadi' if dp >= 3 else 'susayadi' if dp <= -3 else 'deyarli o‘zgarmaydi'; fr = 'усилится' if dp >= 3 else 'ослабнет' if dp <= -3 else 'почти не изменится'
            lu.append(f"{wu} ustida markazida bosim {son(a['p'])} gektopaskal bo‘lgan antisiklon" + (f" {DIR_UZ[o]} siljiydi va {fu}." if moves else f" joyida turadi va {fu}."))
            lr.append(f"Над {wr} — антициклон с давлением в центре {round(a['p'])} гектопаскалей; он" + (f" смещается {DIR_RU[o]} и {fr}." if moves else f" стоит на месте и {fr}."))
        else:
            fu = 'chuqurlashadi' if dp <= -3 else 'to‘ladi' if dp >= 3 else 'deyarli o‘zgarmaydi'; fr = 'углубится' if dp <= -3 else 'заполнится' if dp >= 3 else 'почти не изменится'
            lu.append(f"{wu} ustida markazida bosim {son(a['p'])} gektopaskal bo‘lgan siklon" + (f" {DIR_UZ[o]} siljiydi va {fu}." if moves else f" deyarli siljimaydi va {fu}."))
            lr.append(f"Над {wr} — циклон с давлением в центре {round(a['p'])} гектопаскалей; он" + (f" смещается {DIR_RU[o]} и {fr}." if moves else f" почти не смещается и {fr}."))
    if hi_near: lu.append('Antisiklon ichida havo pastga tushadi va bulutlar tarqaladi: kunduzi quyoshli, kechalari esa sovuq bo‘ladi.'); lr.append('Внутри антициклона воздух опускается и облака рассеиваются: днём солнечно, а ночи холодные.')
    elif lo_near: lu.append('Siklon atrofida havo ko‘tariladi: bulutlar quyuqlashadi, yog‘ingarchilik ehtimoli ortadi.'); lr.append('Вокруг циклона воздух поднимается: облачность уплотняется, растёт вероятность осадков.')
    if lu: S.append(dict(id='eurasia', kind='msl', uz=' '.join(lu), ru=' '.join(lr), title_uz='Bosim tizimlari · dengiz sathida', title_ru='Барические системы · у поверхности'))
    # 3 · the air masses at 850 hPa over the 7 days, and why the temperature changes (the direction from the analysed advection)
    t8 = F['t850_uz']; st = F['steps']
    hB = (dt.datetime.combine(d0, dt.time()) + dt.timedelta(days=7) - (run + TZ)).total_seconds() / 3600
    ix = [i for i, x in enumerate(st) if x <= hB]; kmax = max(ix, key=lambda i: t8[i]); kmin = min(ix, key=lambda i: t8[i])
    dU = lambda i: 'bugun' if D(st[i]).date() == d0 else f"{WD_UZ[D(st[i]).weekday()]} kuni"; dR = lambda i: 'сегодня' if D(st[i]).date() == d0 else WD_RU_ACC[D(st[i]).weekday()]
    WF = F.get('wind850_from') or []; wf = octant(WF[kmax]) if len(WF) > kmax and WF[kmax] is not None else None; cf = octant(WF[kmin]) if len(WF) > kmin and WF[kmin] is not None else None
    pre_uz = 'Bir yarim kilometr balandlikda, sakkiz yuz ellik gektopaskal sathida, O‘zbekiston ustidagi havo'; pre_ru = 'На высоте около полутора километров, на уровне 850 гектопаскалей, воздух над Узбекистаном'
    if t8[kmax] - t8[0] >= 1.5:
        uz3 = f"{pre_uz} {dU(kmax)} {to_uz(t8[kmax])} isiydi: {FROM_UZ[wf] + ' ' if wf is not None else ''}iliqroq havo kirib keladi — bu iliq adveksiya."
        ru3 = f"{pre_ru} {dR(kmax)} прогреется до {deg_ru_g(t8[kmax])}: {FROM_RU[wf] + ' ' if wf is not None else ''}поступает более тёплый воздух — это тёплая адвекция."
        if kmin > kmax and t8[kmax] - t8[kmin] >= 3:
            uz3 += f" Keyin, {dU(kmin)}, {FROM_UZ[cf] + ' ' if cf is not None else ''}sovuqroq havo keladi va harorat {to_uz(t8[kmin])} pasayadi — sovuq adveksiya."
            ru3 += f" Затем, {dR(kmin)}, {FROM_RU[cf] + ' ' if cf is not None else ''}придёт более холодный воздух — до {deg_ru_g(t8[kmin])}: холодная адвекция."
    elif t8[0] - t8[kmin] >= 1.5:
        uz3 = f"{pre_uz} {dU(kmin)} {to_uz(t8[kmin])} soviydi: {FROM_UZ[cf] + ' ' if cf is not None else ''}sovuq havo oqimi kuchayadi — bu sovuq adveksiya."
        ru3 = f"{pre_ru} {dR(kmin)} охладится до {deg_ru_g(t8[kmin])}: {FROM_RU[cf] + ' ' if cf is not None else ''}усиливается приток холода — это холодная адвекция."
    else:
        uz3 = f"{pre_uz} hafta davomida deyarli o‘zgarmaydi: harorat {deg_uz(t8[0])} atrofida. Yangi havo massasi kirib kelmaydi."
        ru3 = f"{pre_ru} в течение недели почти не меняется: около {deg_ru(t8[0])}. Новая воздушная масса не поступает."
    S.append(dict(id='air', kind='t850', uz=uz3, ru=ru3, title_uz='Havo massalari · 850 gPa', title_ru='Воздушные массы · 850 гПа'))
    # 4 · the upper air: 500 hPa and the jet
    wv = F['z500_wave_ca']; mean_w = sum(wv) / len(wv)
    jet = [j for j in F['jet_ca'] if j['max']]; jm = max(jet, key=lambda j: j['max']) if jet else None
    blk = max(F['blocking_30_90E']) if F.get('blocking_30_90E') else 0
    uz4 = 'Besh kilometr balandlikda, besh yuz gektopaskal sathida, Markaziy Osiyo ustida ' + ('balandlik tizmasi ustunlik qiladi: bu quruq va barqaror ob-havoni qo‘llab-quvvatlaydi.' if mean_w > 3 else 'sovuq havo botig‘i joylashgan: bu ob-havoning beqarorligini oshiradi.' if mean_w < -3 else 'havo oqimi asosan g‘arbdan sharqqa yo‘nalgan.')
    ru4 = 'На высоте пяти километров, на уровне 500 гектопаскалей, над Центральной Азией ' + ('преобладает высотный гребень: он поддерживает сухую и устойчивую погоду.' if mean_w > 3 else 'находится высотная ложбина с холодным воздухом: погода становится неустойчивой.' if mean_w < -3 else 'поток направлен в основном с запада на восток.')
    if jm:
        jd = D(jm['step']); uz4 += f" Reaktiv oqim {WD_UZ[jd.weekday()]} kuni sekundiga {son(jm['max'])} metrgacha kuchayadi va atmosfera tizimlarini sharqqa olib o‘tadi."
        ru4 += f" Струйное течение {WD_RU_ACC[jd.weekday()]} усилится до {round(jm['max'])} метров в секунду и будет переносить атмосферные системы на восток."
    if blk >= 0.3: uz4 += ' Ural va G‘arbiy Sibir sektorida atmosfera blokirovkasi belgilari bor: tizimlar sekin harakatlanadi.'; ru4 += ' В секторе Урала и Западной Сибири есть признаки блокирования: системы смещаются медленно.'
    S.append(dict(id='upper', kind='upper', uz=uz4, ru=ru4, title_uz='Yuqori qatlamlar · 500 va 250 gPa', title_ru='Верхние слои · 500 и 250 гПа'))
    # 5 · Uzbekistan: temperature (Tashkent day by day, the west, the south) and why
    tk = W.get('tk', [])
    uz5, ru5 = 'Bugun O‘zbekistonda', 'Сегодня в Узбекистане'
    if tk:
        h0, l0 = tk[0]['hi'], tk[0]['lo']
        uz5 = f"Bugun O‘zbekistonda havo sovuq: Toshkentda kunduzi {deg_uz(h0)}, kechasi {deg_uz(l0)}." if h0 <= 5 else f"Bugun O‘zbekistonda Toshkentda kunduzi {deg_uz(h0)}, kechasi {deg_uz(l0)}."
        ru5 = f"Сегодня в Узбекистане холодно: в Ташкенте днём {deg_ru(h0)}, ночью {deg_ru(l0)}." if h0 <= 5 else f"Сегодня в Ташкенте днём {deg_ru(h0)}, ночью {deg_ru(l0)}."
        seq = [(day(x['day']), x['hi']) for x in tk[1:] if x['hi'] is not None]
        uz5 += ' Keyingi kunlarda Toshkentda kunduzgi harorat: ' + ', '.join(f"{WD_UZ[a_.weekday()]} {deg_uz(h)}" for a_, h in seq) + '.'
        ru5 += ' Дальше днём в Ташкенте: ' + ', '.join(f"{WD_RU_ACC[a_.weekday()]} {deg_ru(h)}" for a_, h in seq) + '.'
    cp, wp = W.get('coldest_place'), W.get('warmest_place')
    if cp: uz5 += f" Eng sovuq kecha {WD_UZ[day(cp['day']).weekday()]} kuni {cp['place']}da — {deg_uz(cp['t'])}."; ru5 += f" Самая холодная ночь — {WD_RU_ACC[day(cp['day']).weekday()]} в {RU_LOC[cp['place']]}: {deg_ru(cp['t'])}."
    if wp: uz5 += f" Eng iliq kunduz {WD_UZ[day(wp['day']).weekday()]} kuni {wp['place']}da — {deg_uz(wp['t'])}."; ru5 += f" Самый тёплый день — {WD_RU_ACC[day(wp['day']).weekday()]} в {RU_LOC[wp['place']]}: {deg_ru(wp['t'])}."
    if hi_near: uz5 += ' Ochiq osmon tufayli kechalari issiqlik tez yo‘qoladi, shuning uchun tun va kun harorati orasidagi farq katta.'; ru5 += ' Из-за ясного неба ночью тепло быстро уходит, поэтому разница между дневной и ночной температурой большая.'
    S.append(dict(id='uz_t', kind='uz_t', uz=uz5, ru=ru5, title_uz='O‘zbekiston · havo harorati', title_ru='Узбекистан · температура воздуха'))
    # 6 · precipitation (the model's 6-h totals; the phase from the model's own snowfall)
    pr = [x for x in W.get('precip', []) if x['places']]
    if pr:
        u6, r6 = [], []
        for x in pr[:3]:
            dd = day(x['day']); pl = sorted(x['places'], key=lambda p: -(p['mm'] or 0))[:3]
            snow = sum((p['sn'] or 0) for p in pl) >= 0.5 * sum((p['mm'] or 0) for p in pl)
            u6.append(f"{WD_UZ[dd.weekday()].capitalize()} kuni {', '.join(p['place'] + 'da' for p in pl)} {'qor' if snow else 'yomg‘ir'} yog‘ishi mumkin, {son(max(p['mm'] for p in pl))} millimetrgacha")
            r6.append(f"{WD_RU_ACC[dd.weekday()].capitalize()} {'снег' if snow else 'дождь'} возможен в {', '.join(RU_LOC[p['place']] for p in pl)}, до {round(max(p['mm'] for p in pl))} миллиметров")
        uz6 = 'Yog‘ingarchilik: ' + '. '.join(u6) + '.'; ru6 = 'Осадки: ' + '. '.join(r6) + '.'
        pcs = [p['pc'] for x in pr for p in x['places'] if p['pc'] is not None]
        if pcs: uz6 += f" Ansambl bo‘yicha ehtimol {son(max(pcs))} foizgacha."; ru6 += f" Вероятность по ансамблю — до {max(pcs)} %."
    else:
        uz6 = 'Hafta davomida O‘zbekistonda sezilarli yog‘ingarchilik kutilmaydi: antisiklon havoni quruq ushlab turadi.' if hi_near else 'Hafta davomida O‘zbekistonda sezilarli yog‘ingarchilik kutilmaydi.'
        ru6 = 'Существенных осадков в Узбекистане на неделе не ожидается: антициклон держит воздух сухим.' if hi_near else 'Существенных осадков в Узбекистане на неделе не ожидается.'
    S.append(dict(id='uz_p', kind='uz_p', uz=uz6, ru=ru6, title_uz='O‘zbekiston · yog‘ingarchilik', title_ru='Узбекистан · осадки'))
    # 7 · clouds
    cl = [x for x in W.get('cloud', []) if x['uz'] is not None]
    if cl:
        clear = [day(x['day']) for x in cl if x['uz'] < 30]; over = [day(x['day']) for x in cl if x['uz'] >= 70]
        kn = lambda L_: 'kuni' if len(L_) == 1 else 'kunlari'
        uz7 = 'Bulutlilik: ' + (f"{', '.join(WD_UZ[c_.weekday()] for c_ in clear[:3])} {kn(clear[:3])} osmon asosan ochiq" if clear else 'ochiq kunlar kam')
        ru7 = 'Облачность: ' + (f"{', '.join(WD_RU[c_.weekday()] for c_ in clear[:3])} — в основном ясно" if clear else 'ясных дней мало')
        if over: uz7 += f", {', '.join(WD_UZ[c_.weekday()] for c_ in over[:3])} {kn(over[:3])} esa bulutli."; ru7 += f"; {', '.join(WD_RU[c_.weekday()] for c_ in over[:3])} — облачно."
        else: uz7 += '.'; ru7 += '.'
        S.append(dict(id='uz_c', kind='uz_c', uz=uz7, ru=ru7, title_uz='O‘zbekiston · bulutlilik', title_ru='Узбекистан · облачность'))
    # 8 · the models: agreement (not a probability), the ensemble range, the change since yesterday
    E = (F.get('ens') or {}).get('centres', {}); tke = E.get('Toshkent', {})
    ag = F.get('agreement_tashkent', []); good = [a_ for a_ in ag if a_['spread'] <= 2]; bad = [a_ for a_ in ag if a_['spread'] > 3]
    uz8 = 'ECMWF IFS, AIFS va GFS modellari Toshkent uchun kunduzgi haroratda ' + ('hafta boshida bir-biriga yaqin.' if len(good) >= 3 else 'sezilarli farq qiladi.')
    ru8 = 'Модели ECMWF IFS, AIFS и GFS по дневной температуре в Ташкенте ' + ('в начале недели близки друг к другу.' if len(good) >= 3 else 'заметно расходятся.')
    if bad: bd = day(bad[0]['day']); uz8 += f" {WD_UZ[bd.weekday()].capitalize()} kunidan farq {son(bad[0]['spread'])} darajagacha ortadi."; ru8 += f" С {bd.day} {MON_RU[bd.month - 1]} расхождение растёт до {round(bad[0]['spread'])} {'градуса' if round(bad[0]['spread']) % 10 == 1 and round(bad[0]['spread']) % 100 != 11 else 'градусов'}."
    if tke and days[-1] in tke:
        q = tke[days[-1]]['hi']; ld = day(days[-1])
        uz8 += f" Ellik variantli ansambl bo‘yicha {WD_UZ[ld.weekday()]} kuni Toshkentda kunduzgi harorat {deg_uz(q[0])}dan {gacha(deg_uz(q[2]))} bo‘lishi mumkin: noaniqlik ortib boradi."
        ru8 += f" По ансамблю из 50 вариантов {WD_RU_ACC[ld.weekday()]} днём в Ташкенте от {deg_ru_g(q[0])} до {deg_ru_g(q[2])}: неопределённость растёт."
    ch = [c for c in F.get('change_tashkent', []) if abs(c['d']) >= 2]
    if ch:
        c = max(ch, key=lambda c: abs(c['d'])); cdd = day(c['day'])
        uz8 += f" Kechagi hisobga nisbatan {WD_UZ[cdd.weekday()]} kuni uchun prognoz {son(c['d'])} darajaga {'iliqroq' if c['d'] > 0 else 'sovuqroq'}."
        ru8 += f" По сравнению со вчерашним расчётом прогноз на {WD_RU_A[cdd.weekday()]} стал {'теплее' if c['d'] > 0 else 'холоднее'} на {abs(round(c['d']))} {GR(abs(round(c['d'])))}."
    S.append(dict(id='models', kind='models', uz=uz8, ru=ru8, title_uz='Modellar taqqoslash', title_ru='Сравнение моделей'))
    # 9 · the week in one paragraph
    if cp and wp:
        uz9 = (f"Xulosa: eng sovuq kecha — {WD_UZ[day(cp['day']).weekday()]}, {cp['place']}da {deg_uz(cp['t'])}; eng iliq kunduz — {WD_UZ[day(wp['day']).weekday()]}, {wp['place']}da {deg_uz(wp['t'])}. "
               + ('Hafta boshidagi prognoz ishonchli, oxiriga borib noaniqlik ortadi.' if len(good) >= 3 else 'Modellar o‘rtasidagi farq tufayli prognozni kuzatib boring.'))
        ru9 = (f"Итог: самая холодная ночь — {WD_RU[day(cp['day']).weekday()]}, {RU_PL[cp['place']]}, {deg_ru(cp['t'])}; самый тёплый день — {WD_RU[day(wp['day']).weekday()]}, {RU_PL[wp['place']]}, {deg_ru(wp['t'])}. "
               + ('Прогноз на начало недели надёжен, к её концу неопределённость растёт.' if len(good) >= 3 else 'Модели расходятся — следите за обновлениями прогноза.'))
        S.append(dict(id='end', kind='end', uz=uz9, ru=ru9, title_uz='Hafta xulosasi', title_ru='Итоги недели'))
    json.dump(dict(run=F['run'], period_uz=rng_uz, period_ru=rng_ru, days=days, scenes=S), open(d / 'script.json', 'w'), ensure_ascii=False, indent=1)
    for s_ in S: print(s_['id'], '|', s_['uz']); print('   ', s_['ru'])


if __name__ == '__main__':
    main()
