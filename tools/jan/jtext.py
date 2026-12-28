"""OSMON · Yanvar prognozi — the narration (UZ / RU) from jan.json; every number comes from the analysis.
  python3 tools/jan/jtext.py DIR → DIR/script.json (scenes in the order of the film)"""
import json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from script import son, deg_uz, deg_ru, FROM_UZ, FROM_RU, RU_LOC, RU_PL, WD_UZ, WD_RU
import datetime as dt
def ordz(n):
    w = son(n); return w + ('nchi' if w[-1] in 'aeiou' else 'inchi')

ORIG = [((44, 63.3, 33.5, 39.8), 'Eron', 'Ирана'), ((52.5, 66.7, 35.1, 42.8), 'Turkmaniston', 'Туркменистана'), ((46.5, 54.5, 37, 47), 'Kaspiy dengizi', 'Каспийского моря'),
        ((38, 52, 25, 37), 'Iroq va Fors ko‘rfazi', 'Ирака и Персидского залива'), ((20, 38, 30, 42), 'O‘rta yer dengizi', 'Средиземного моря'),
        ((36, 46.5, 37, 44), 'Kavkaz va Turkiya', 'Кавказа и Турции'), ((73, 100, 42, 56), 'Qozog‘istonning sharqi va Jung‘oriya', 'востока Казахстана и Джунгарии'),
        ((46, 73, 43, 56), 'Qozog‘iston', 'Казахстана'), ((60, 110, 56, 75), 'Sibir', 'Сибири')]
NUM_RU = {1: 'первая', 2: 'вторая', 3: 'третья'}; NUM_UZ = {1: 'Birinchi', 2: 'Ikkinchi', 3: 'Uchinchi'}
DAYS_UZ = {1: 'birinchidan o‘ninchi yanvargacha', 2: 'o‘n birinchidan yigirmanchi yanvargacha', 3: 'yigirma birinchidan o‘ttiz birinchi yanvargacha'}
DAYS_RU = {1: 'с первого по десятое января', 2: 'с одиннадцатого по двадцатое января', 3: 'с двадцать первого по тридцать первое января'}


def origin(p):
    for (a, b, c, d), u, r in ORIG:
        if a <= p[0] <= b and c <= p[1] <= d: return u, r
    return None, None


def octant_from(p, to=(64.5, 42.0)):
    ang = math.degrees(math.atan2((p[0] - to[0]) * math.cos(math.radians(42)), p[1] - to[1])) % 360; return int(((ang + 22.5) % 360) // 45)


def tcat(dT):
    if dT <= -2.5: return 'me’yordan ancha sovuq', 'значительно холоднее нормы', 'cold2'
    if dT <= -1.0: return 'me’yordan sovuqroq', 'холоднее нормы', 'cold1'
    if dT < 1.0: return 'me’yorga yaqin', 'около нормы', 'norm'
    if dT < 2.5: return 'me’yordan iliqroq', 'теплее нормы', 'warm1'
    return 'me’yordan ancha iliq', 'значительно теплее нормы', 'warm2'


def pcat(p):
    if p < 50: return 'me’yordan ancha kam', 'значительно меньше нормы'
    if p < 80: return 'me’yordan kam', 'меньше нормы'
    if p <= 120: return 'me’yorga yaqin', 'около нормы'
    if p <= 170: return 'me’yordan ko‘p', 'больше нормы'
    return 'me’yordan ancha ko‘p', 'значительно больше нормы'


CONF = {'high': ('yuqori', 'высокая'), 'medium': ('o‘rtacha', 'средняя'), 'low': ('past', 'низкая')}


def pct_uz(p): return f"me’yorning {son(round(p / 10) * 10)} foizi atrofida"
def pct_ru(p): return f"примерно {round(p / 10) * 10} процентов нормы"


def main():
    d = pathlib.Path(sys.argv[1]); J = json.load(open(d / 'jan.json')); S = []
    S.append(dict(id='intro', kind='intro', title_uz='Yanvar · dekadalar bo‘yicha prognoz', title_ru='Январь · прогноз по декадам',
                  uz='Yanvar oyida ob-havo qanday bo‘ladi? Modellar asosida yanvarning uch dekadasi bo‘yicha taxminiy prognoz. Harorat va yog‘ingarchilik ko‘p yillik me’yor bilan solishtiriladi. '
                     'Strelkalar havo qayerdan kelishini ko‘rsatadi: yashil — nam havo, ko‘k — Sibir antisiklonidan keladigan sovuq havo.',
                  ru='Какой будет погода в январе? Ориентировочный прогноз по трём декадам января на основе моделей. Температура и осадки сравниваются с многолетней нормой. '
                     'Стрелки показывают, откуда приходит воздух: зелёная — влажный воздух, синяя — холодный воздух сибирского антициклона.'))
    for R in J['decades']:
        k = R['k']; H = dict(R['high'], p=R.get('sh_daily_mean') or R['high']['p']); uz, ru = [], []
        uz.append(f"{NUM_UZ[k]} dekada, {DAYS_UZ[k]}."); ru.append(f"{NUM_RU[k].capitalize()} декада, {DAYS_RU[k]}.")
        uz.append(f"Sibir antisikloni markazida bosim ming {son(round(H['p']) - 1000)} gektopaskal atrofida.")
        ru.append(f"В центре сибирского антициклона давление около {round(H['p'])} {'гектопаскаля' if round(H['p']) % 10 == 1 and round(H['p']) % 100 != 11 else 'гектопаскалей'}.")
        sh = R.get('siberian_high')
        if sh and abs(sh['d']) >= 2:
            uz.append(f"Bu odatdagidan {'kuchliroq' if sh['d'] > 0 else 'kuchsizroq'}."); ru.append(f"Это {'сильнее' if sh['d'] > 0 else 'слабее'} обычного.")
        if R.get('cold_from_high'):
            o = octant_from(R['cold_path'][0]); uz.append(f"Uning chekkasi bo‘ylab O‘zbekistonga {FROM_UZ[o]} sovuq va quruq havo oqib keladi.")
            ru.append(f"По его периферии в Узбекистан {FROM_RU[o]} затекает холодный сухой воздух.")
        mp = R.get('moist_path')
        if mp and len(mp) > 20:
            ou, orr = origin(mp[-1]); o = octant_from(mp[-1])
            uz.append(f"Nam havo {FROM_UZ[o]}" + (f", {ou} tomonidan" if ou else '') + " keladi" + (" — yog‘ingarchilik shu oqim bilan bog‘liq." if R['uz_pct'] >= 80 else ', ammo bu oqim sust.'))
            ru.append(f"Влажный воздух приходит {FROM_RU[o]}" + (f", со стороны {orr}" if orr else '') + ("; с этим потоком связаны осадки." if R['uz_pct'] >= 80 else ', но этот поток слабый.'))
        S.append(dict(id=f'd{k}_circ', kind='anim', k=k, title_uz=f"{k}-dekada · havo qayerdan keladi", title_ru=f"{k}-я декада · откуда приходит воздух", uz=' '.join(uz), ru=' '.join(ru)))
        tk = R['places']['Toshkent']; tu, tr, _ = tcat(R['uz_d_t']); pu, pr = pcat(R['uz_pct'])
        uz = [f"Harorat O‘zbekiston bo‘yicha {tu}.", f"Toshkentda kunduzi taxminan {deg_uz(tk['hi'])}, kechasi {deg_uz(tk['lo'])}.",
              f"Yog‘ingarchilik {pu}: {pct_uz(R['uz_pct'])}."]
        ru = [f"Температура по Узбекистану {tr}.", f"В Ташкенте днём около {deg_ru(tk['hi'])}, ночью {deg_ru(tk['lo'])}.", f"Осадки {pr}: {pct_ru(R['uz_pct'])}."]
        w = R['wettest']
        if w[2] and w[2] >= 120 and w[1] >= 10:
            uz.append(f"Eng ko‘p yog‘in {w[0]}da kutiladi — taxminan {son(round(w[1]))} millimetr."); ru.append(f"Больше всего осадков ожидается в {RU_LOC[w[0]]} — около {round(w[1])} {'миллиметра' if round(w[1]) % 10 == 1 and round(w[1]) % 100 != 11 else 'миллиметров'}.")
        if R.get('uz_d_t_ens') is not None and abs(R['uz_d_t_gefs'] - R['uz_d_t_ens']) >= 1.5:
            c = 'sovuqroq' if R['uz_d_t_ens'] < R['uz_d_t_gefs'] else 'iliqroq'; cr = 'холоднее' if R['uz_d_t_ens'] < R['uz_d_t_gefs'] else 'теплее'
            uz.append(f"ECMWF ansambli GEFSga qaraganda {c}, shuning uchun ikkalasining o‘rtachasi olindi."); ru.append(f"Ансамбль ECMWF {cr}, чем GEFS, поэтому взято среднее двух моделей.")
        cf = R.get('cfs')
        if cf:
            if R.get('cfs_agrees'):
                uz.append("Uchinchi model — Amerikaning CFS modeli — ham shunga yaqin natija bermoqda."); ru.append("Третья модель — американская CFS — даёт близкий результат.")
            else:
                tu2 = tcat(cf['uz_d_t'])[0]; tr2 = tcat(cf['uz_d_t'])[1]
                uz.append(f"Amerikaning CFS modeli esa boshqacha: harorat {tu2}" + (f", yog‘in {pct_uz(cf['uz_pct'])}." if cf['uz_pct'] is not None else '.'))
                ru.append(f"Американская модель CFS расходится: температура {tr2}" + (f", осадки {pct_ru(cf['uz_pct'])}." if cf['uz_pct'] is not None else '.'))
        uz.append(f"Prognoz ishonchliligi {CONF[R['conf']][0]}."); ru.append(f"Надёжность прогноза {CONF[R['conf']][1]}.")
        S.append(dict(id=f'd{k}_uz', kind='uz', k=k, title_uz=f"{k}-dekada · O‘zbekiston", title_ru=f"{k}-я декада · Узбекистан", uz=' '.join(uz), ru=' '.join(ru)))
    M = J.get('month')
    if M:
        w = max(M, key=lambda r: r['hi']); c = min(M, key=lambda r: r['lo']); wd = dt.date.fromisoformat(w['day']); cd = dt.date.fromisoformat(c['day'])
        n1 = sum(1 for r in M if r['mm'] >= 1.0); T = J['month_totals']['Toshkent']
        uz = [f"Toshkentda yanvar kunma-kun. Eng iliq kun — {ordz(wd.day)} yanvar, {WD_UZ[wd.weekday()]}: kunduzi taxminan {deg_uz(w['hi'])}.",
              f"Eng sovuq tun — {ordz(cd.day)} yanvar, {WD_UZ[cd.weekday()]}: {deg_uz(c['lo'])}."]
        ru = [f"Ташкент по дням января. Самый тёплый день — {wd.day} января, {WD_RU[wd.weekday()]}: днём около {deg_ru(w['hi'])}.",
              f"Самая холодная ночь — {cd.day} января, {WD_RU[cd.weekday()]}: {deg_ru(c['lo'])}."]
        if T['pct']: uz.append(f"Oy davomida jami taxminan {son(round(T['mm']))} millimetr yog‘in — {pct_uz(T['pct'])}."); ru.append(f"За месяц около {round(T['mm'])} {'миллиметра' if round(T['mm']) % 10 == 1 and round(T['mm']) % 100 != 11 else 'миллиметров'} — {pct_ru(T['pct'])}.")
        if False: S.append(dict(id='tk', kind='tk', title_uz='Toshkent · yanvar kunma-kun', title_ru='Ташкент · январь по дням', uz=' '.join(uz), ru=' '.join(ru)))
        tt = sorted(J['month_totals'].items(), key=lambda kv: -kv[1]['mm']); a1, z1, z2 = tt[0], tt[-1], tt[-2]
        uz = [f"Butun oy bo‘yicha eng ko‘p yog‘in {a1[0]}da — taxminan {son(round(a1[1]['mm']))} millimetr" + (", bu me’yordan ko‘p." if (a1[1]['pct'] or 0) > 120 else '.'),
              f"Eng kam yog‘in {z1[0]} va {z2[0]}da — {son(round(min(z1[1]['mm'], z2[1]['mm'])))}–{son(round(max(z1[1]['mm'], z2[1]['mm'])))} millimetr.",
              'Tog‘ oldi hududlarida yog‘in ko‘proq: nam havo tog‘larga urilib yuqoriga ko‘tariladi, soviydi va yog‘in beradi.']
        mmg = lambda v: 'миллиметра' if round(v) % 10 == 1 and round(v) % 100 != 11 else 'миллиметров'
        ru = [f"За весь месяц больше всего осадков в {RU_LOC[a1[0]]} — около {round(a1[1]['mm'])} {mmg(a1[1]['mm'])}" + (", это больше нормы." if (a1[1]['pct'] or 0) > 120 else '.'),
              f"Меньше всего — в {RU_LOC[z1[0]]} и {RU_LOC[z2[0]]}: {round(min(z1[1]['mm'], z2[1]['mm']))}–{round(max(z1[1]['mm'], z2[1]['mm']))} миллиметров.",
              'В предгорьях осадков больше: влажный воздух натыкается на горы, поднимается, охлаждается и отдаёт влагу.']
        S.append(dict(id='acc', kind='acc', title_uz='Yanvar · jami yog‘ingarchilik', title_ru='Январь · сумма осадков', uz=' '.join(uz), ru=' '.join(ru)))
    D = J['decades']; warmest = max(D, key=lambda r: r['uz_d_t']); wettest = max(D, key=lambda r: r['uz_pct'])
    ORD_UZ = {1: 'birinchi', 2: 'ikkinchi', 3: 'uchinchi'}; ORD_RU = {1: 'первая', 2: 'вторая', 3: 'третья'}; ORD_RU_P = {1: 'первой', 2: 'второй', 3: 'третьей'}
    uz = [f"Xulosa. Yanvarning eng iliq davri — {ORD_UZ[warmest['k']]} dekada, eng ko‘p yog‘in {ORD_UZ[wettest['k']]} dekadada kutiladi.",
          'Uzoq muddatli prognoz taxminiy: ikkinchi va uchinchi dekada uchun ishonchlilik pastroq. Prognoz yangilanib boriladi.']
    ru = [f"Итог. Самый тёплый период января — {ORD_RU[warmest['k']]} декада, больше всего осадков ожидается в {ORD_RU_P[wettest['k']]} декаде.",
          'Долгосрочный прогноз ориентировочный: для второй и третьей декады надёжность ниже. Прогноз будет обновляться.']
    S.append(dict(id='end', kind='end', title_uz='Yanvar · xulosa', title_ru='Январь · итог', uz=' '.join(uz), ru=' '.join(ru)))
    json.dump(dict(scenes=S), open(d / 'script.json', 'w'), ensure_ascii=False, indent=1)
    for s in S: print(s['id'], '|', s['uz'], '\n   ', s['ru'])


if __name__ == '__main__':
    main()
