"""OSMON · El Niño, La Niña va Sibir antisikloni — the narration (UZ / RU).
The ENSO state and outlook are the NOAA Climate Prediction Center's (ENSO Diagnostic Discussion, 10.12.2026), paraphrased; the map and the
chart are NOAA OISST / CPC data; the Siberian High numbers come from the January analysis (GEFS) and the NCEP/NCAR 1991–2020 normal.
  python3 tools/enso/etext.py ENSODIR JANDIR → ENSODIR/script.json, ENSODIR/facts.json"""
import json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from script import son, gacha
def ga(w): return w + ('qa' if w.endswith('q') else 'ka' if w.endswith('k') else 'ga')

E = pathlib.Path(sys.argv[1]); J = pathlib.Path(sys.argv[2])
W = json.load(open(E / 'weekly.json')); jan = json.load(open(J / 'jan.json')); N = np.load(J / 'normals.npz')
# the weekly Niño-3.4 record: the strongest weeks of the past events and now
yr = lambda w: int(w['week'][-4:]); peaks = {}
for w in W:
    y = yr(w); mo = w['week'][2:5]; season = y if mo in ('JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC') else y - 1   # an event peaks around the turn of the year
    if w['nino34'] > peaks.get(season, (-9, ''))[0]: peaks[season] = (w['nino34'], w['week'])
top = sorted(((v, k, wk) for k, (v, wk) in peaks.items()), reverse=True)[:5]; now = W[-1]
record = now['nino34'] >= top[0][0] - 1e-6
F = dict(now=now, top=[dict(season=k, max=v, week=wk) for v, k, wk in top], record=record)
# the Siberian High: the decade-mean centre (GEFS) and the normal centre (NCEP/NCAR, January)
sh = [dict(k=R['k'], p=R.get('sh_daily_mean') or R['high']['p']) for R in jan['decades']]   # the mean of the daily centres (as in the films' charts)
if 'slp' in N.files:
    LA, LO = N['slp_lat'], N['slp_lon']; NS = N['slp']; nm = NS[:31].mean(0) if NS.shape[0] >= 31 else NS[0]
    sel = np.ix_((LA >= 35) & (LA <= 65), (LO >= 50) & (LO <= 125)); F['sh_normal'] = round(float(np.nanmax(nm[sel])), 1)
F['sh'] = sh; json.dump(F, open(E / 'facts.json', 'w'), indent=1)
print('weekly now', now, 'top', top, 'record', record, 'SH', sh, F.get('sh_normal'))

def ordz(n):
    w = son(n); return w + ('nchi' if w[-1] in 'aeiouo‘' else 'inchi')
y0 = yr(W[0])
S = []
S.append(dict(id='intro', kind='intro', title_uz='El Niño va La Niña', title_ru='Эль-Ниньо и Ла-Нинья',
              uz='El Niño va La Niña — Tinch okeanining ekvator qismidagi suv haroratining tabiiy tebranishi. U bir necha yilda bir takrorlanadi va butun dunyo ob-havosiga ta’sir qiladi. '
                 'Xaritada okean yuzasidagi suv haroratining me’yordan farqi: qizil — iliqroq, ko‘k — sovuqroq.',
              ru='Эль-Ниньо и Ла-Нинья — естественные колебания температуры воды в экваториальной части Тихого океана. Они повторяются раз в несколько лет и влияют на погоду всей планеты. '
                 'На карте — отклонение температуры поверхности океана от нормы: красное — теплее, синее — холоднее.'))
S.append(dict(id='walker', kind='walker', title_uz='El Niño qanday paydo bo‘ladi', title_ru='Как возникает Эль-Ниньо',
              uz='Odatda passat shamollari sharqdan g‘arbga esadi va iliq suvni Indoneziya tomonga haydaydi. Shu yerda qalin bulutlar paydo bo‘lib, kuchli yomg‘ir yog‘adi. '
                 'El Niño paytida passatlar susayadi, iliq suv sharqqa, Janubiy Amerika qirg‘oqlari tomon tarqaladi. Yomg‘irli bulutlar ham okeanning markaziy va sharqiy qismiga ko‘chadi.',
              ru='Обычно пассаты дуют с востока на запад и сгоняют тёплую воду к Индонезии. Там образуются мощные облака и ливни. '
                 'Во время Эль-Ниньо пассаты ослабевают, тёплая вода растекается на восток, к берегам Южной Америки. Дождевые облака тоже смещаются в центральную и восточную часть океана.'))
S.append(dict(id='now', kind='now', title_uz='Hozirgi holat · kuchli El Niño', title_ru='Сейчас · сильное Эль-Ниньо',
              uz='Hozir kuchli El Niño davom etmoqda. AQSh Iqlim prognozi markazi ma’lumotiga ko‘ra, noyabrda Niño uch butun o‘ndan to‘rt hududining nisbiy indeksi plyus ikki butun o‘ndan uch darajaga yetdi. '
                 'Okeanning sharqiy qismida suv me’yordan besh darajadan ham ko‘proq iliq. Kuchli yoki juda kuchli El Niño yanvar–mart oylarida saqlanishi ehtimoli sakson bir foizdan yuqori.',
              ru='Сейчас продолжается сильное Эль-Ниньо. По данным Центра климатических прогнозов США, в ноябре относительный индекс района Ниньо-3.4 достиг плюс 2,3 градуса. '
                 'В восточной части океана вода теплее нормы более чем на 5 градусов. Вероятность того, что сильное или очень сильное Эль-Ниньо сохранится в январе–марте, — более 81 процента.'))
t1 = top[1][1] if record else top[0][1]
S.append(dict(id='chart', kind='chart', title_uz=f'Niño-3.4 · {y0}-yildan buyon', title_ru=f'Ниньо-3.4 · с {y0} года',
              uz=f"Grafikda — Niño uch butun o‘ndan to‘rt hududida suv haroratining me’yordan farqi, har hafta, {ordz(y0)} yildan buyon. "
                 f"Avvalgi eng kuchli hodisa — {ordz(t1)}–{ordz(t1 + 1)} yillardagi El Niño. " + ('Haftalik ko‘rsatkich bo‘yicha hozirgi qiymat butun kuzatuv davridagi eng yuqori.' if record else 'Hozirgi hodisa u bilan bir qatorda turibdi.'),
              ru=f"На графике — отклонение температуры воды от нормы в районе Ниньо-3.4, по неделям, с {y0} года. "
                 f"Самое сильное прежнее событие — Эль-Ниньо {t1}–{t1 + 1} годов. " + ('По недельному индексу нынешнее значение — самое высокое за весь период наблюдений.' if record else 'Нынешнее событие сопоставимо с ним.')))
S.append(dict(id='nina', kind='nina', title_uz='La Niña · teskari holat', title_ru='Ла-Нинья · обратная фаза',
              uz='La Niña — buning aksi. Passatlar kuchayadi, okeanning sharqida chuqurdan sovuq suv ko‘tariladi. Xaritada ikki ming o‘ninchi yil dekabridagi kuchli La Niña. '
                 'Prognozga ko‘ra, El Niño bahorda susayadi, yozda neytral holat kutiladi, kelasi yil kuziga kelib esa La Niña ehtimoli biroz yuqoriroq.',
              ru='Ла-Нинья — обратная фаза. Пассаты усиливаются, на востоке океана к поверхности поднимается холодная вода из глубины. На карте — сильная Ла-Нинья в декабре 2010 года. '
                 'По прогнозу, Эль-Ниньо ослабнет весной, летом ожидается нейтральная фаза, а к осени следующего года Ла-Нинья немного более вероятна.'))
d2 = next((R for R in jan['decades'] if R['k'] == 2), None); wet = d2 and d2['uz_pct'] >= 120
S.append(dict(id='asia', kind='asia', title_uz='O‘zbekistonga ta’siri', title_ru='Влияние на Узбекистан',
              uz='O‘zbekistonga ta’siri qanday? Ilmiy tadqiqotlarga ko‘ra, El Niño yillarida Markaziy va Janubi-g‘arbiy Osiyoda sovuq mavsum o‘rtacha namroq kechadi: janubi-g‘arbdan nam havo oqimlari kuchayadi. '
                 'Ammo bu kafolat emas — har bir qish o‘ziga xos.' + (' Yanvar uchun modellar ham ikkinchi dekadada janubi-g‘arbdan nam havo va me’yordan ko‘p yog‘in ko‘rsatmoqda.' if wet else ''),
              ru='Как это влияет на Узбекистан? По научным исследованиям, в годы Эль-Ниньо холодный сезон в Центральной и Юго-Западной Азии в среднем более влажный: усиливаются влажные потоки с юго-запада. '
                 'Но это не гарантия — каждая зима своя.' + (' Модели на январь тоже показывают во второй декаде влажный воздух с юго-запада и осадки больше нормы.' if wet else '')))
S.append(dict(id='sh', kind='sh', title_uz='Sibir antisikloni', title_ru='Сибирский антициклон',
              uz='Endi Sibir antisikloni. Qishda uzun tunlar va qor bilan qoplangan yer havoni kuchli sovutadi. Sovuq havo og‘ir, u yer yuzasiga cho‘kadi va yuqori bosim markazi — antisiklon hosil bo‘ladi. '
                 'Bu Shimoliy yarimshardagi eng kuchli bosim tizimi, u yanvarda avjiga chiqadi. Uning chekkasidan sovuq havo Qozog‘iston orqali O‘zbekistonga oqib keladi: osmon ochiq, kechalari qattiq sovuq, vodiylarda tuman.',
              ru='Теперь сибирский антициклон. Зимой длинные ночи и заснеженная земля сильно выхолаживают воздух. Холодный воздух тяжёлый, он оседает у земли, и образуется область высокого давления — антициклон. '
                 'Это самая мощная барическая система Северного полушария, пика она достигает в январе. С его периферии холодный воздух через Казахстан стекает в Узбекистан: небо ясное, ночью сильные морозы, в долинах туманы.'))
p = [round(x['p']) for x in sh]; nrm = F.get('sh_normal')
uzn = f" Bu me’yordan {son(round(p[0] - nrm))} gektopaskal yuqori." if nrm and p[0] - nrm >= 2 else ''
run_ = f" Это на {round(p[0] - nrm)} гектопаскалей выше нормы." if nrm and p[0] - nrm >= 2 else ''
S.append(dict(id='shjan', kind='shjan', title_uz='Sibir antisikloni · yanvarda', title_ru='Сибирский антициклон · в январе',
              uz=f"Modellarga ko‘ra, yanvarning birinchi dekadasida antisiklon markazida bosim ming {son(p[0] - 1000)} gektopaskal atrofida bo‘ladi.{uzn} "
                 f"Ikkinchi dekadada u {gacha('ming ' + son(p[1] - 1000))} susayadi va janubi-g‘arbdan nam havo kirishiga yo‘l ochiladi. Uchinchi dekadada yana biroz kuchayib, {ga('ming ' + son(p[2] - 1000))} yetadi.",
              ru=f"По моделям, в первой декаде января давление в центре антициклона будет около {p[0]} гектопаскалей.{run_} "
                 f"Во второй декаде он ослабнет до {p[1]} и откроет путь влажному воздуху с юго-запада. В третьей декаде он снова немного усилится — до {p[2]}."))
S.append(dict(id='end', kind='end', title_uz='Xulosa', title_ru='Итог',
              uz='Xulosa: Tinch okeanida kuchli El Niño, u bahorda susayishi kutiladi. Sibir antisikloni yanvar boshida kuchli, keyin susayadi. Prognozlarni Osmon kanalida kuzatib boring.',
              ru='Итог: в Тихом океане сильное Эль-Ниньо, весной оно, по прогнозу, ослабнет. Сибирский антициклон в начале января сильный, затем ослабевает. Следите за прогнозами на канале Osmon.'))
json.dump(dict(scenes=S), open(E / 'script.json', 'w'), ensure_ascii=False, indent=1)
for s in S: print(s['id'], '|', s['uz'], '\n   ', s['ru'])
