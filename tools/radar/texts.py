"""Osmon ob-havo · the text under each film (the owner's brief, 24.12.2026), written from the film's OWN ECMWF data.

  analyze(...)  → facts: numbers, places and times taken from the same fields the film shows (nothing else)
  compose(facts) → the Telegram caption, Uzbek first, then Russian, identical facts, ≤ 1024 characters
  check(facts, caption) → the problems found (numbers not in the facts, tags, length, dates); an empty list = publishable

Rules kept here: no canned weather comments — every sentence is chosen by the facts and carries their numbers; no causes (cyclones,
fronts, air masses) — the open data analysed does not show them; a short summary when the facts are thin; units always given;
the run and the period always given; the calculated visibility is never called an observation."""
import datetime as dt, html, re
import numpy as np

TZ = dt.timedelta(hours=5)
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
# the mountain points of Uzbekistan (Tog‘li hududlar): Chimyon, Pskem, the Angren plateau, Zomin, Hisor (Boysun)
MOUNT = [('m_chim', 70.03, 41.55), ('m_psk', 70.35, 41.95), ('m_ang', 70.25, 41.05), ('m_zom', 68.40, 39.60), ('m_his', 67.25, 38.35)]
GROUP_KEYS = {'tash': ['tc', 'to', 'si'], 'east': ['an', 'na', 'fe'], 'centre': ['nv', 'bu', 'sa', 'ji'], 'south': ['qa', 'su'], 'north': ['qq', 'xo']}
GN = {'uz': {'tash': 'Toshkent', 'east': 'Farg‘ona vodiysi', 'centre': 'Markaz', 'south': 'Janub', 'north': 'Qoraqalpog‘iston, Xorazm'},
      'ru': {'tash': 'Ташкент', 'east': 'Ферганская долина', 'centre': 'Центр', 'south': 'Юг', 'north': 'Каракалпакстан, Хорезм'}}
GL = {'uz': {'tash': 'Toshkent va Sirdaryoda', 'east': 'Farg‘ona vodiysida', 'centre': 'markaziy viloyatlarda', 'south': 'janubiy viloyatlarda', 'north': 'Qoraqalpog‘iston va Xorazmda'},
      'ru': {'tash': 'в Ташкенте и Сырдарье', 'east': 'в Ферганской долине', 'centre': 'в центральных областях', 'south': 'в южных областях', 'north': 'в Каракалпакстане и Хорезме'}}
TERR = {'uz': {'uz': 'O‘zbekiston', 'world': 'Butun dunyo', 'europe': 'Yevropa', 'asia': 'Osiyo'}, 'ru': {'uz': 'Узбекистан', 'world': 'Весь мир', 'europe': 'Европа', 'asia': 'Азия'}}
PER = {'uz': {'48h': '48 soat', '72h': '72 soat', '7d': '7 kun', '14d': '14 kun'}, 'ru': {'48h': '48 часов', '72h': '72 часа', '7d': '7 дней', '14d': '14 дней'}}
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'


# ── numbers as they are written ─────────────────────────────────────────────────────────────────────────────────────────────────────
def t(v): r = int(round(v)); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}°C'
def mm(v, L): return (f'{v:.1f}'.replace('.', ',') if v < 10 else f'{v:.0f}') + (' mm' if L == 'uz' else ' мм')
def pc(v): return f'{int(round(v))}%'
def day(d, L): d = d if isinstance(d, dt.date) else dt.date.fromisoformat(d); return f'{d.day}-{MON["uz"][d.month - 1]}' if L == 'uz' else f'{d.day} {MON["ru"][d.month - 1]}'
def when(ts, L):
    x = dt.datetime.fromisoformat(ts.replace('Z', '')) + TZ
    part = (['kechasi', 'ertalab', 'kunduzi', 'kechqurun'] if L == 'uz' else ['ночью', 'утром', 'днём', 'вечером'])[0 if x.hour < 6 else 1 if x.hour < 12 else 2 if x.hour < 18 else 3]
    return f'{day(x.date(), L)} {part}' if L == 'uz' else f'{day(x.date(), L)} {part}'
def span(a, b, L):
    a = dt.datetime.fromisoformat(a.replace('Z', '')) + TZ; b = dt.datetime.fromisoformat(b.replace('Z', '')) + TZ
    if L == 'uz': return (f'{a.day}–{b.day}-{MON["uz"][b.month - 1]}' if a.month == b.month else f'{day(a.date(), "uz")} – {day(b.date(), "uz")}') + f', {b.year}-yil'
    return (f'{a.day}–{b.day} {MON["ru"][b.month - 1]}' if a.month == b.month else f'{day(a.date(), "ru")} – {day(b.date(), "ru")}') + f' {b.year} г.'


# ── the analysis ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def analyze(kind, per, terr, times, cent, snow=None, ser=None, regions=None, names=None, run=None, res='0p1', unc_after=None):
    """times: the steps' valid times (UTC datetimes; for precipitation the END of each interval); cent: per step {key: value} at the centres
    (Uzbekistan) or value cities (world); snow: the same for the snow water (precipitation); ser: the chart's series; regions: {name: series}
    (world: land means of the big regions); names: {key: (uz, ru)}."""
    T_ = [x.strftime('%Y-%m-%dT%H:%MZ') for x in times]
    F = dict(kind=kind, per=per, terr=terr, run=run, res=res, first=T_[0], last=T_[-1], hours=round((times[-1] - times[0]).total_seconds() / 3600) + (3 if kind == 'precip' and per in ('48h', '72h') else 6 if kind == 'precip' else 0))
    days = [(x + TZ).date() for x in times]
    keys = list(cent[0].keys()) if cent else []
    val = lambda k: np.array([c.get(k, np.nan) for c in cent], float)
    if terr == 'uz':
        G = {g: [k for k in ks if k in keys] for g, ks in GROUP_KEYS.items()}
        F['groups'] = {}
        for g, ks in G.items():
            if not ks: continue
            A = np.vstack([val(k) for k in ks])              # keys × steps
            if kind == 'temp':
                F['groups'][g] = dict(min=float(np.nanmin(A)), max=float(np.nanmax(A)), tmin=T_[int(np.nanargmin(np.nanmin(A, 0)))], tmax=T_[int(np.nanargmax(np.nanmax(A, 0)))])
            elif kind == 'precip':
                tot = np.nansum(A, 1); sw = np.vstack([np.array([s.get(k, 0) for s in snow], float) for k in ks]) if snow else np.zeros_like(A)
                wet = np.where(np.nanmax(A, 0) >= 0.2)[0]
                F['groups'][g] = dict(sum=float(np.nanmax(tot)), mean=float(np.nanmean(tot)), snow=float(np.nanmax(np.nansum(np.minimum(sw, A), 1))),
                                      peak=float(np.nanmax(A)), tpeak=T_[int(np.nanargmax(np.nanmax(A, 0)))] if np.nanmax(A) > 0 else None,
                                      start=T_[int(wet[0])] if len(wet) else None, end=T_[int(wet[-1])] if len(wet) else None)
            elif kind == 'cloud':
                m = np.nanmean(A, 0); F['groups'][g] = dict(mean=float(np.nanmean(m)), min=float(np.nanmin(m)), max=float(np.nanmax(m)))
            else:   # fog: visibility estimate (km) at the centres
                low = np.where(np.nanmin(A, 0) < 1.0)[0]
                F['groups'][g] = dict(low=float(np.nanmin(A)), hours=3 * len(low), start=T_[int(low[0])] if len(low) else None, end=T_[int(low[-1])] if len(low) else None)
    # the chart's series by date (Tashkent for Uzbekistan's temperature / precipitation / cloud; the area share for fog; land means elsewhere)
    if ser is not None:
        by = {}
        for d, v in zip(days, ser): by.setdefault(d.isoformat(), []).append(float(v))
        if kind == 'temp':
            F['days'] = {d: [min(v), max(v)] for d, v in by.items()}; ds = sorted(F['days'])
            if len(ds) > 1:
                ch = [(ds[i + 1], round(F['days'][ds[i + 1]][1] - F['days'][ds[i]][1])) for i in range(len(ds) - 1)]; d_, c_ = max(ch, key=lambda x: abs(x[1]))
                if abs(c_) >= 3: F['change'] = [d_, c_]
        elif kind == 'precip': F['days'] = {d: sum(v) for d, v in by.items()}
        else: F['days'] = {d: float(np.mean(v)) if kind == 'cloud' else max(v) for d, v in by.items()}
        if kind == 'fog' and len(ser): i = int(np.argmax(ser)); F['peak'] = [T_[i], float(ser[i])]
    if regions:
        F['regions'] = {}
        for r, s in regions.items():
            s = np.asarray(s, float)
            F['regions'][r] = dict(sum=float(np.nansum(s))) if kind == 'precip' else dict(first=float(np.nanmean(s[:max(1, len(s) // 7)])), last=float(np.nanmean(s[-max(1, len(s) // 7):])),
                                                                                              mean=float(np.nanmean(s)), min=float(np.nanmin(s)), max=float(np.nanmax(s)))
    if names and keys and terr != 'uz':
        if kind == 'temp':
            hi = max(keys, key=lambda k: np.nanmax(val(k))); lo = min(keys, key=lambda k: np.nanmin(val(k)))
            F['cities'] = dict(hot=[hi, float(np.nanmax(val(hi)))], cold=[lo, float(np.nanmin(val(lo)))])
        elif kind == 'precip':
            tot = {k: float(np.nansum(val(k))) for k in keys}; F['cities'] = dict(wet=[[k, tot[k]] for k in sorted(keys, key=lambda k: -tot[k])[:3] if tot[k] >= 1])
        elif kind == 'cloud':
            mean = {k: float(np.nanmean(val(k))) for k in keys}; F['cities'] = dict(clear=min(keys, key=mean.get), dull=max(keys, key=mean.get), cm=mean[min(keys, key=mean.get)], dm=mean[max(keys, key=mean.get)])
        F['names'] = {k: list(names[k]) for k in keys if k in names}
        if terr == 'asia':   # Central Asia: the neighbours' main cities (the panel)
            ca = [k for k in keys if k.startswith('ca:') and k not in ('ca:tc', 'ca:to', 'ca:si', 'ca:ji', 'ca:sa', 'ca:fe', 'ca:na', 'ca:an', 'ca:qa', 'ca:su', 'ca:bu', 'ca:nv', 'ca:xo', 'ca:qq')]
            if ca and kind == 'temp': F['ca'] = dict(cold=[min(ca, key=lambda k: np.nanmin(val(k))), float(min(np.nanmin(val(k)) for k in ca))], warm=[max(ca, key=lambda k: np.nanmax(val(k))), float(max(np.nanmax(val(k)) for k in ca))])
            if ca and kind == 'precip':
                tot = {k: float(np.nansum(val(k))) for k in ca}; w = max(ca, key=tot.get); F['ca'] = dict(wet=[w, tot[w]])
    if per == '14d' and ser is not None and len(ser) > 8:
        half = len(ser) // 2
        F['weeks'] = [float(np.sum(ser[:half])), float(np.sum(ser[half:]))] if kind == 'precip' else [float(np.mean(ser[:half])), float(np.mean(ser[half:]))]   # precipitation: the week's total
        if unc_after: F['unc_after'] = unc_after
    return F


# ── the writing ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _uz(F):
    return F['terr'] == 'uz'


def headline(F, L):
    """the main weather news of the period, from the facts"""
    k, G, D = F['kind'], F.get('groups', {}), F.get('days', {})
    ds = sorted(D)
    if k == 'temp':
        R = F.get('regions') or {}
        if R:   # world / Europe / Asia: what most of the big regions do
            up = sum(1 for x in R.values() if x['last'] - x['first'] >= 3); dn = sum(1 for x in R.values() if x['first'] - x['last'] >= 3)
            if dn > len(R) / 2: return 'Ko‘pchilik hududlarda havo soviydi' if L == 'uz' else 'В большинстве регионов похолодание'
            if up > len(R) / 2: return 'Ko‘pchilik hududlarda havo iliydi' if L == 'uz' else 'В большинстве регионов потепление'
            if up and dn: return 'Hududlar bo‘yicha harorat turlicha o‘zgaradi' if L == 'uz' else 'Температура по регионам меняется по-разному'
        if ds and len(ds) > 1:
            d0, d1 = D[ds[0]][1], D[ds[-1]][1]
            if d1 - d0 >= 4: return 'Havo sezilarli iliydi' if L == 'uz' else 'Ожидается заметное потепление'
            if d0 - d1 >= 4: return 'Havo sezilarli soviydi' if L == 'uz' else 'Ожидается заметное похолодание'
        if G and min(g['min'] for g in G.values()) <= -10: return 'Kuchli sovuq saqlanadi' if L == 'uz' else 'Сохранятся сильные морозы'
        return 'Harorat sezilarli o‘zgarmaydi' if L == 'uz' else 'Температура существенно не изменится'
    if k == 'precip':
        C_ = F.get('cities') or {}
        tot = max((g['sum'] for g in G.values()), default=max([w[1] for w in C_.get('wet', [])] + list(D.values()) + [0]))
        if tot < 0.5: return 'Asosan yog‘insiz ob-havo' if L == 'uz' else 'Преимущественно без осадков'
        if tot < 3: return 'Ayrim hududlarda kuchsiz yog‘in' if L == 'uz' else 'Местами слабые осадки'
        sn = sum(g['snow'] for g in G.values()) / max(1e-6, sum(g['sum'] for g in G.values())) if G else 0
        if sn >= 0.6: return 'Qor yog‘ishi kutiladi' if L == 'uz' else 'Ожидается снег'
        return 'Yomg‘ir va qor aralash yog‘ingarchilik' if (sn >= 0.25 and L == 'uz') else 'Дождь и мокрый снег' if sn >= 0.25 else ('Yog‘ingarchilik kutiladi' if L == 'uz' else 'Ожидаются осадки')
    if k == 'cloud':
        m = np.mean([g['mean'] for g in G.values()]) if G else np.mean(list(D.values()) or [50])
        return ('Asosan ochiq havo' if L == 'uz' else 'Преимущественно ясно') if m < 30 else ('Bulutli havo ustunlik qiladi' if L == 'uz' else 'Преобладает облачная погода') if m > 70 else ('O‘zgaruvchan bulutlilik' if L == 'uz' else 'Переменная облачность')
    if k == 'fog':
        hrs = max((g['hours'] for g in G.values()), default=0)
        return ('Tuman xavfi mavjud' if L == 'uz' else 'Возможен туман') if hrs else ('Tuman xavfi past' if L == 'uz' else 'Риск тумана низкий')
    return ''


def body(F, L):
    """(the summary for the quote, the lines of dynamics / regions, one important change)"""
    k, G, D = F['kind'], F.get('groups', {}), F.get('days', {})
    ds = sorted(D); out_q, rows, note = '', [], ''
    order = [g for g in ['tash', 'east', 'centre', 'south', 'north'] if g in G]
    if _uz(F) and G:
        if k == 'temp':
            lo = min(order, key=lambda g: G[g]['min']); hi = max(order, key=lambda g: G[g]['max'])
            out_q = (f"Eng past harorat — {GL['uz'][lo]}: <b>{t(G[lo]['min'])}</b>, eng yuqori — {GL['uz'][hi]}: <b>{t(G[hi]['max'])}</b>." if L == 'uz'
                     else f"Самая низкая температура — {GL['ru'][lo]}: <b>{t(G[lo]['min'])}</b>, самая высокая — {GL['ru'][hi]}: <b>{t(G[hi]['max'])}</b>.")
            if len(ds) > 1 and not F.get('weeks'):
                a_, b_ = ds[0], ds[-1]
                out_q += (f" Toshkentda kunduzgi harorat {day(a_, 'uz')}dagi <b>{t(D[a_][1])}</b> dan {day(b_, 'uz')}da <b>{t(D[b_][1])}</b> gacha {'ko‘tariladi' if D[b_][1] > D[a_][1] else 'pasayadi' if D[b_][1] < D[a_][1] else 'o‘zgarmaydi'}, tungi eng past — <b>{t(min(v[0] for v in D.values()))}</b>."
                          if L == 'uz' else f" В Ташкенте дневная температура {'повысится' if D[b_][1] > D[a_][1] else 'понизится' if D[b_][1] < D[a_][1] else 'не изменится'}: с <b>{t(D[a_][1])}</b> {day(a_, 'ru')} до <b>{t(D[b_][1])}</b> {day(b_, 'ru')}, ночной минимум — <b>{t(min(v[0] for v in D.values()))}</b>.")
            rows = [f"▪️ {GN[L][g]} <b>{t(G[g]['min'])[:-2]}…{t(G[g]['max'])}</b>" for g in order]
            if len(ds) > 1 and False:
                if F.get('change'): d_, c_ = F['change']; note = (f"Toshkentda {day(d_, 'uz')} kunduzgi harorat <b>{abs(round(c_))}°</b> ga {'ko‘tariladi' if c_ > 0 else 'pasayadi'}." if L == 'uz'
                                         else f"В Ташкенте {day(d_, 'ru')} дневная температура {'повысится' if c_ > 0 else 'понизится'} на <b>{abs(round(c_))}°</b>.")
                dyn = ' · '.join(f"{day(d, L)}: {t(D[d][0])}…{t(D[d][1])}" for d in ds[1:4] or ds[:3])
                rows = [('<i>Toshkent: ' if L == 'uz' else '<i>Ташкент: ') + dyn + '</i>'] + rows
        elif k == 'precip':
            wet = [g for g in order if G[g]['sum'] >= 0.5]
            if not wet:
                out_q = 'Hisob bo‘yicha sezilarli yog‘in kutilmaydi: yig‘indi hamma hududlarda 0,5 mm dan kam.' if L == 'uz' else 'Существенных осадков по модели не ожидается: суммы везде меньше 0,5 мм.'
            else:
                top = max(wet, key=lambda g: G[g]['sum']); g = G[top]
                kindw = ('qor' if g['snow'] >= 0.6 * g['sum'] else 'yomg‘ir va qor' if g['snow'] >= 0.25 * g['sum'] else 'yomg‘ir') if L == 'uz' else \
                        ('снег' if g['snow'] >= 0.6 * g['sum'] else 'дождь со снегом' if g['snow'] >= 0.25 * g['sum'] else 'дождь')
                out_q = (f"Eng ko‘p yog‘in {GL['uz'][top]}: <b>{mm(g['sum'], 'uz')}</b> gacha ({kindw}). Eng kuchli — {when(g['tpeak'], 'uz')}, 3 soatda <b>{mm(g['peak'], 'uz')}</b>."
                         if L == 'uz' else f"Больше всего осадков {GL['ru'][top]}: до <b>{mm(g['sum'], 'ru')}</b> ({kindw}). Пик — {when(g['tpeak'], 'ru')}, <b>{mm(g['peak'], 'ru')}</b> за 3 часа.")
                for gg in order:
                    x = G[gg]
                    if x['sum'] < 0.2: rows.append(f"▪️ {GN[L][gg]} — {'yog‘insiz' if L == 'uz' else 'без осадков'}"); continue
                    sn = f" ({'qor' if L == 'uz' else 'снег'} {mm(x['snow'], L)})" if x['snow'] >= 0.2 else ''
                    rows.append(f"▪️ {GN[L][gg]} <b>{mm(x['sum'], L)}</b>{sn}")
                st = min((G[gg]['start'] for gg in wet if G[gg]['start']), default=None); en = max((G[gg]['end'] for gg in wet if G[gg]['end']), default=None)
                if st and en: out_q += (f" Yog‘ingarchilik {when(st, 'uz')}dan {when(en, 'uz')}gacha." if L == 'uz' else f" Осадки — с {when(st, 'ru')} до {when(en, 'ru')}.")
            if D and max(D.values()) >= 0.5:
                d_ = max(D, key=D.get); note = (f"Toshkentda eng ko‘p yog‘in — {day(d_, 'uz')}: <b>{mm(D[d_], 'uz')}</b>." if L == 'uz' else f"В Ташкенте больше всего осадков — {day(d_, 'ru')}: <b>{mm(D[d_], 'ru')}</b>.")
        elif k == 'cloud':
            cl = max(order, key=lambda g: G[g]['mean']); op = min(order, key=lambda g: G[g]['mean'])
            cat = lambda v: (('ochiq' if v < 30 else 'o‘zgaruvchan' if v <= 70 else 'qalin bulutli') if L == 'uz' else ('ясно' if v < 30 else 'переменная облачность' if v <= 70 else 'сплошная облачность'))
            out_q = (f"Eng bulutli {GL['uz'][cl]} (o‘rtacha <b>{pc(G[cl]['mean'])}</b>), eng ochiq {GL['uz'][op]} (<b>{pc(G[op]['mean'])}</b>)." if L == 'uz'
                     else f"Облачнее всего {GL['ru'][cl]} (в среднем <b>{pc(G[cl]['mean'])}</b>), яснее всего {GL['ru'][op]} (<b>{pc(G[op]['mean'])}</b>).")
            rows = [f"▪️ {GN[L][g]} <b>{pc(G[g]['mean'])}</b> ({cat(G[g]['mean'])})" for g in order]
            if len(ds) > 1 and min(ds, key=D.get) != max(ds, key=D.get) and max(D.values()) - min(D.values()) >= 15:
                c_ = min(ds, key=D.get); o_ = max(ds, key=D.get)
                note = (f"Toshkentda eng ochiq kun — {day(c_, 'uz')} (<b>{pc(D[c_])}</b>), eng bulutli — {day(o_, 'uz')} (<b>{pc(D[o_])}</b>)." if L == 'uz'
                        else f"В Ташкенте самый ясный день — {day(c_, 'ru')} (<b>{pc(D[c_])}</b>), самый облачный — {day(o_, 'ru')} (<b>{pc(D[o_])}</b>).")
        elif k == 'fog':
            fg = [g for g in order if G[g]['hours']]
            if not fg: out_q = 'Hisob bo‘yicha markazlarda ko‘rinish 1 km dan pasaymaydi.' if L == 'uz' else 'По расчёту видимость в центрах не опускается ниже 1 км.'
            else:
                w = max(fg, key=lambda g: G[g]['hours'])
                out_q = (f"Tuman ehtimoli eng yuqori {GL['uz'][w]}: {when(G[w]['start'], 'uz')}dan {when(G[w]['end'], 'uz')}gacha, jami taxminan <b>{G[w]['hours']} soat</b>. Yo‘llarda ehtiyot bo‘ling."
                         if L == 'uz' else f"Наибольшая вероятность тумана {GL['ru'][w]}: с {when(G[w]['start'], 'ru')} до {when(G[w]['end'], 'ru')}, всего около <b>{G[w]['hours']} ч</b>. На дорогах будьте осторожны.")
                rows = [f"▪️ {GN[L][g]}: {when(G[g]['start'], L)} – {when(G[g]['end'], L)}" for g in fg]
            note = '<i>Ko‘rinish — model ma’lumotlari (T, Td, shamol) bo‘yicha diagnostik baho, kuzatuv emas.</i>' if L == 'uz' else '<i>Видимость — диагностическая оценка по данным модели (T, Td, ветер), не наблюдения.</i>'
    else:
        C, N = F.get('cities', {}), F.get('names', {})
        nm = lambda key: (N.get(key) or [key.replace('ca:', ''), key.replace('ca:', '')])[0 if L == 'uz' else 1]
        if k == 'temp' and C:
            out_q = (f"Eng issiq — {nm(C['hot'][0])}: <b>{t(C['hot'][1])}</b>; eng sovuq — {nm(C['cold'][0])}: <b>{t(C['cold'][1])}</b>." if L == 'uz'
                     else f"Теплее всего — {nm(C['hot'][0])}: <b>{t(C['hot'][1])}</b>; холоднее всего — {nm(C['cold'][0])}: <b>{t(C['cold'][1])}</b>.")
        if k == 'precip' and C.get('wet'):
            out_q = ('Hafta davomida eng ko‘p yog‘in: ' if L == 'uz' else 'Больше всего осадков за неделю: ') + ', '.join(f"{nm(a)} <b>{mm(b, L)}</b>" for a, b in C['wet']) + '.'
        if k == 'cloud' and C:
            out_q = (f"Eng ochiq — {nm(C['clear'])} (<b>{pc(C['cm'])}</b>), eng bulutli — {nm(C['dull'])} (<b>{pc(C['dm'])}</b>)." if L == 'uz'
                     else f"Яснее всего — {nm(C['clear'])} (<b>{pc(C['cm'])}</b>), облачнее всего — {nm(C['dull'])} (<b>{pc(C['dm'])}</b>).")
        R = F.get('regions', {})
        for r, x in R.items():
            rn = REGION_N[L].get(r, r)
            if k == 'temp': rows.append(f"▪️ {rn}: <b>{t(x['min'])} … {t(x['max'])}</b>" + (f" ({'isish' if L == 'uz' else 'потепление'})" if x['last'] - x['first'] >= 3 else f" ({'sovish' if L == 'uz' else 'похолодание'})" if x['first'] - x['last'] >= 3 else ''))
            elif k == 'precip': rows.append(f"▪️ {rn}: <b>{mm(x['sum'], L)}</b>")
            else: rows.append(f"▪️ {rn}: <b>{pc(x['mean'])}</b>")
        if F.get('ca'):
            ca = F['ca']
            if 'cold' in ca: note = (f"Markaziy Osiyo: eng sovuq — {nm(ca['cold'][0])} (<b>{t(ca['cold'][1])}</b>), eng iliq — {nm(ca['warm'][0])} (<b>{t(ca['warm'][1])}</b>)." if L == 'uz'
                                     else f"Центральная Азия: холоднее всего — {nm(ca['cold'][0])} (<b>{t(ca['cold'][1])}</b>), теплее всего — {nm(ca['warm'][0])} (<b>{t(ca['warm'][1])}</b>).")
            if 'wet' in ca and ca['wet'][1] >= 1: note = (f"Markaziy Osiyoda eng ko‘p yog‘in — {nm(ca['wet'][0])}: <b>{mm(ca['wet'][1], 'uz')}</b>." if L == 'uz' else f"В Центральной Азии больше всего осадков — {nm(ca['wet'][0])}: <b>{mm(ca['wet'][1], 'ru')}</b>.")
    if F.get('weeks'):
        w1, w2 = F['weeks']; u = '°C' if k == 'temp' else ' mm' if k == 'precip' else '%'
        f_ = (lambda v: t(v)) if k == 'temp' else (lambda v: mm(v, L)) if k == 'precip' else pc
        where = ('Toshkentda ' if L == 'uz' else 'в Ташкенте ') if (_uz(F) and k != 'fog') else ''
        what = (('yig‘indi' if L == 'uz' else 'сумма') if k == 'precip' else ('o‘rtacha' if L == 'uz' else 'в среднем'))
        out_q += (f" {where.capitalize()}{what}: 1-hafta <b>{f_(w1)}</b>, 2-hafta <b>{f_(w2)}</b>." if L == 'uz'
                  else f" {('В Ташкенте ' if where else '')}{what if where else what.capitalize()}: 1-я неделя <b>{f_(w1)}</b>, 2-я неделя <b>{f_(w2)}</b>.")
    return out_q, rows, note


REGION_N = {'uz': {'na': 'Shimoliy Amerika', 'sa': 'Janubiy Amerika', 'eu': 'Yevropa', 'af': 'Afrika', 'as': 'Osiyo', 'oc': 'Avstraliya va Okeaniya',
                   'en': 'Shimoliy Yevropa', 'ew': 'G‘arbiy Yevropa', 'ec': 'Markaziy Yevropa', 'es': 'Janubiy Yevropa', 'ee': 'Sharqiy Yevropa',
                   'ac': 'Markaziy Osiyo', 'ae': 'Sharqiy Osiyo', 'aso': 'Janubiy Osiyo', 'am': 'Yaqin Sharq', 'asb': 'Sibir'},
            'ru': {'na': 'Северная Америка', 'sa': 'Южная Америка', 'eu': 'Европа', 'af': 'Африка', 'as': 'Азия', 'oc': 'Австралия и Океания',
                   'en': 'Северная Европа', 'ew': 'Западная Европа', 'ec': 'Центральная Европа', 'es': 'Южная Европа', 'ee': 'Восточная Европа',
                   'ac': 'Центральная Азия', 'ae': 'Восточная Азия', 'aso': 'Южная Азия', 'am': 'Ближний Восток', 'asb': 'Сибирь'}}
# the big regions of the world films (lon0, lat0, lon1, lat1 of the land means)
REGIONS = {'world': {'na': (-170, 15, -50, 75), 'sa': (-82, -56, -34, 13), 'eu': (-11, 35, 40, 71), 'af': (-18, -35, 52, 37), 'as': (40, 5, 150, 75), 'oc': (112, -47, 179, -10)},
           'europe': {'en': (4, 55, 32, 71), 'ew': (-11, 43, 8, 59), 'ec': (8, 45, 24, 55), 'es': (-10, 35, 28, 45), 'ee': (24, 44, 41, 60)},
           'asia': {'ac': (46, 35, 88, 55), 'ae': (100, 20, 146, 50), 'aso': (60, 5, 98, 35), 'am': (34, 12, 60, 40), 'asb': (60, 50, 140, 75)}}


def lang(F, L, tier=0):
    """tier 0: everything; 1: without the dynamics line and the note; 2: the quote and the note; 3: the quote only"""
    run = dt.datetime.fromisoformat(F['run'].replace('Z', '')); res = '0,1°' if F.get('res') == '0p1' else '0,25°'
    ic = {'temp': '🌡', 'precip': '🌧', 'cloud': '☁️', 'fog': '🌫'}[F['kind']]
    title = f"{ic} <b>{headline(F, L)}</b>"
    sub = f"<b>{TERR[L][F['terr']]}</b> · {PER[L][F['per']]} · {span(F['first'], F['last'], L)}" + ((' · <i>7-kundan keyin noaniqlik yuqori</i>' if L == 'uz' else ' · <i>после 7-го дня неопределённость выше</i>') if F['per'] == '14d' else '')
    q, rows, note = body(F, L)
    src = f"<i>ECMWF IFS {res}</i>"   # the run's date and hour stay in the admin panel, not under the post (the owner, 25.12.2026)
    out = [title, sub]
    if q: out.append(f'<blockquote>{q}</blockquote>')
    if tier == 0: out += rows
    elif tier == 1: out += [r for r in rows if not r.startswith('<i>')]
    if note and tier in (0, 2): out.append(note)
    out.append(src)
    return '\n'.join(out)


def tglen(h): return len(html.unescape(re.sub(r'<[^>]+>', '', h)).encode('utf-16-le')) // 2


def compose(F):
    """Uzbek first, then Russian, with the SAME facts: the richest level of detail that fits Telegram's 1024"""
    for tier in (0, 1, 2, 3):
        c = '\n\n'.join([lang(F, 'uz', tier), lang(F, 'ru', tier), FOOT])
        if tglen(c) <= 1024: return c
    return '\n\n'.join([lang(F, 'uz', 3), lang(F, 'ru', 3)])


def compose_one(F, L):
    """the bot's reply under a film: ONE language (the user's), the richest level of detail that fits 1024"""
    for tier in (0, 1, 2, 3):
        c = lang(F, L, tier) + '\n\n' + FOOT
        if tglen(c) <= 1024: return c
    return lang(F, L, 3)


def check(F, cap):
    """the problems: tags, length, the run, the period, numbers that are not in the facts"""
    bad = []
    if tglen(cap) > 1024: bad.append(f'length {tglen(cap)}')
    for tag in ('b', 'i', 'blockquote'):
        if cap.count(f'<{tag}>') != cap.count(f'</{tag}>'): bad.append(f'unbalanced <{tag}>')
    run = dt.datetime.fromisoformat(F['run'].replace('Z', ''))
    if re.search(r'(hisob|прогон) \d', cap): bad.append('the run is under the post (admin panel only)')
    if not re.search(r'(cyclon|циклон|антициклон|фронт|front|havo massa|воздушн\w+ масс)', cap, re.I) is None: bad.append('a cause the data do not show')
    nums = set()
    def walk(x):
        if isinstance(x, dict): [walk(v) for v in x.values()]
        elif isinstance(x, (list, tuple)): [walk(v) for v in x]
        elif isinstance(x, (int, float)) and not isinstance(x, bool): nums.update({int(round(x)), abs(int(round(x))), round(abs(x), 1)})
    walk(F)
    for m in re.finditer(r'<b>([+−]?)(\d+(?:,\d)?)(°C|°| mm| мм|%| soat| ч)?</b>', cap):   # every bold number must be a fact
        v = float(m.group(2).replace(',', '.'))
        if v not in nums and int(v) not in nums: bad.append(f'number {m.group(0)} not in the facts')
    uz_nums = re.findall(r'<b>[^<]*?(\d+(?:,\d)?)', cap.split('\n\n')[0]); ru_part = cap.split('\n\n')[1] if cap.count('\n\n') >= 2 else ''
    if ru_part and sorted(uz_nums) != sorted(re.findall(r'<b>[^<]*?(\d+(?:,\d)?)', ru_part)) and '\n▪️' in ru_part: bad.append('uz and ru numbers differ')
    return bad
