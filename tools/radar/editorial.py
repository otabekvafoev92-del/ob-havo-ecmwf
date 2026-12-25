"""Osmon Editorial Engine (the owner's brief, 25.12.2026) — the text under every weather film, written like a meteorologist-editor,
from the SAME ECMWF data the film is drawn from.

  facts(inputs)      → the analysis: numbers, places and times taken only from the film's own fields (no invented events, no causes)
  write(F, L, tier)  → one language: headline · period · summary · the key point (Telegram blockquote) · regions · source
  compose(F)         → the channel caption: Uzbek, then Russian, the same facts, ≤ 1024 characters (the richest tier that fits)
  compose_one(F, L)  → the bot's reply: one language
  check(F, caption)  → the problems found; an empty list = publishable. A caption that fails falls back to a neutral summary.

Inputs (render.py, OSMON_TEXT_INPUTS): kind, per, terr, times (UTC; for precipitation the END of each step), cen (per step {point: value}:
the 14 centres, the mountain points m_*, or the value cities), csn (snow water, precipitation), ser (the chart's series), regs (world
regions), names, run, res, unc. Units: temperature °C, precipitation mm per step, cloud %, fog visibility km (a diagnostic estimate)."""
import datetime as dt, hashlib, html, re
import numpy as np

TZ = dt.timedelta(hours=5)
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
# the seven areas of Uzbekistan (the brief, §3): every centre in exactly one area; the mountains from their own points
AREAS = [('tash', ['tc', 'to']), ('east', ['an', 'na', 'fe']), ('centre', ['sa', 'ji', 'si']), ('desert', ['nv', 'bu']),
         ('qx', ['qq', 'xo']), ('south', ['qa', 'su']), ('mount', ['m_chim', 'm_psk', 'm_ang', 'm_zom', 'm_his'])]
AN = {'uz': {'tash': 'Toshkent shahri va viloyati', 'east': 'Farg‘ona vodiysi', 'centre': 'Markaziy hududlar', 'desert': 'Shimoliy va cho‘l hududlari',
             'qx': 'Qoraqalpog‘iston va Xorazm', 'south': 'Janubiy hududlar', 'mount': 'Tog‘li hududlar'},
      'ru': {'tash': 'Ташкент и Ташкентская область', 'east': 'Ферганская долина', 'centre': 'Центральные районы', 'desert': 'Северные и пустынные районы',
             'qx': 'Каракалпакстан и Хорезм', 'south': 'Южные районы', 'mount': 'Горные районы'}}
AS = {'uz': {'tash': 'Toshkent', 'east': 'Farg‘ona vodiysi', 'centre': 'Markaz', 'desert': 'Cho‘l hududlari', 'qx': 'Qoraqalpog‘iston, Xorazm', 'south': 'Janub', 'mount': 'Tog‘lar'},
      'ru': {'tash': 'Ташкент', 'east': 'Ферганская долина', 'centre': 'Центр', 'desert': 'Пустынные районы', 'qx': 'Каракалпакстан, Хорезм', 'south': 'Юг', 'mount': 'Горы'}}
# where: the locative (uz «-da», ru «в …»)
AL = {'uz': {'tash': 'Toshkent shahri va viloyatida', 'east': 'Farg‘ona vodiysida', 'centre': 'markaziy hududlarda', 'desert': 'shimoliy va cho‘l hududlarida',
             'qx': 'Qoraqalpog‘iston va Xorazmda', 'south': 'janubiy hududlarda', 'mount': 'tog‘li hududlarda'},
      'ru': {'tash': 'в Ташкенте и области', 'east': 'в Ферганской долине', 'centre': 'в центральных районах', 'desert': 'на севере и в пустынных районах',
             'qx': 'в Каракалпакстане и Хорезме', 'south': 'на юге', 'mount': 'в горах'}}
TERR = {'uz': {'uz': 'O‘zbekiston', 'world': 'Dunyo', 'europe': 'Yevropa', 'asia': 'Osiyo'}, 'ru': {'uz': 'Узбекистан', 'world': 'Мир', 'europe': 'Европа', 'asia': 'Азия'}}
PERN = {'uz': {'48h': '48 soatlik prognoz', '72h': '72 soatlik prognoz', '7d': '7 kunlik prognoz', '14d': '14 kunlik prognoz'},
        'ru': {'48h': 'прогноз на 48 часов', '72h': 'прогноз на 72 часа', '7d': 'прогноз на 7 дней', '14d': 'прогноз на 14 дней'}}
SUTKA = {'uz': {'48h': 'ikki sutka', '72h': 'uch sutka', '7d': 'bir hafta', '14d': 'ikki hafta'}, 'ru': {'48h': 'двое суток', '72h': 'трое суток', '7d': 'неделю', '14d': 'две недели'}}
NEAR = {'48h': 'В ближайшие двое суток', '72h': 'В ближайшие трое суток', '7d': 'В ближайшую неделю', '14d': 'В ближайшие две недели'}
REGN = {'uz': {'na': 'Shimoliy Amerika', 'sa': 'Janubiy Amerika', 'eu': 'Yevropa', 'af': 'Afrika', 'as': 'Osiyo', 'oc': 'Avstraliya va Okeaniya',
               'en': 'Shimoliy Yevropa', 'ew': 'G‘arbiy Yevropa', 'ec': 'Markaziy Yevropa', 'es': 'Janubiy Yevropa', 'ee': 'Sharqiy Yevropa',
               'ac': 'Markaziy Osiyo', 'ae': 'Sharqiy Osiyo', 'aso': 'Janubiy Osiyo', 'am': 'Yaqin Sharq', 'asb': 'Sibir'},
        'ru': {'na': 'Северная Америка', 'sa': 'Южная Америка', 'eu': 'Европа', 'af': 'Африка', 'as': 'Азия', 'oc': 'Австралия и Океания',
               'en': 'Северная Европа', 'ew': 'Западная Европа', 'ec': 'Центральная Европа', 'es': 'Южная Европа', 'ee': 'Восточная Европа',
               'ac': 'Центральная Азия', 'ae': 'Восточная Азия', 'aso': 'Южная Азия', 'am': 'Ближний Восток', 'asb': 'Сибирь'}}
REGL = {'uz': {k: v + 'da' if not v.endswith('a') else v + 'da' for k, v in REGN['uz'].items()},
        'ru': {'na': 'в Северной Америке', 'sa': 'в Южной Америке', 'eu': 'в Европе', 'af': 'в Африке', 'as': 'в Азии', 'oc': 'в Австралии и Океании',
               'en': 'на севере Европы', 'ew': 'на западе Европы', 'ec': 'в Центральной Европе', 'es': 'на юге Европы', 'ee': 'на востоке Европы',
               'ac': 'в Центральной Азии', 'ae': 'в Восточной Азии', 'aso': 'в Южной Азии', 'am': 'на Ближнем Востоке', 'asb': 'в Сибири'}}
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'
ICON = {'temp': '🌡', 'precip': '🌧', 'cloud': '☁️', 'fog': '🌫'}
BANNED = r'(anomal|ekstremal|xavfli|аномальн|экстремальн|опасн|циклон|антициклон|атмосферн\w* фронт|havo massa|воздушн\w* масс|Uzgidromet ogohlantir|штормов\w* предупрежд)'


# ── numbers and dates as they are written ───────────────────────────────────────────────────────────────────────────────────────────
def T(v): r = int(round(v)); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}'
def TC(v): return T(v) + '°C'
def RNG(a, b): a, b = int(round(a)), int(round(b)); return TC(a) if a == b else f'{T(a)}…{T(b)}°C'
def MM(v, L): return (f'{v:.1f}'.replace('.', ',') if v < 10 else f'{v:.0f}') + (' mm' if L == 'uz' else ' мм')
def PC(v): return f'{int(round(v))}%'
def loc(ts): return dt.datetime.fromisoformat(ts.replace('Z', '')) + TZ
def day(d, L):
    d = d if isinstance(d, dt.date) else dt.date.fromisoformat(d)
    return f'{d.day}-{MON["uz"][d.month - 1]}' if L == 'uz' else f'{d.day} {MON["ru"][d.month - 1]}'
PART = {'uz': ['tunda', 'ertalab', 'kunduzi', 'kechqurun'], 'ru': ['ночью', 'утром', 'днём', 'вечером']}
PARTFROM = {'uz': ['kechasidan', 'ertalabdan', 'kunduzidan', 'kechqurundan'], 'ru': ['ночи', 'утра', 'полудня', 'вечера']}
PARTTO = {'uz': ['kechasigacha', 'ertalabgacha', 'kunduzigacha', 'kechqurungacha'], 'ru': ['ночи', 'утра', 'полудня', 'вечера']}
def part(x): return 0 if x.hour < 6 else 1 if x.hour < 12 else 2 if x.hour < 18 else 3
def when(ts, L): x = loc(ts); return f'{day(x.date(), L)} {PART[L][part(x)]}' if L == 'uz' else f'{day(x.date(), L)} {PART[L][part(x)]}'
def from_to(a, b, L):
    x, y = loc(a), loc(b)
    if L == 'uz': return f'{day(x.date(), "uz")} {PARTFROM["uz"][part(x)]} {day(y.date(), "uz")} {PARTTO["uz"][part(y)]}'
    return f'с {PARTFROM["ru"][part(x)]} {day(x.date(), "ru")} до {PARTTO["ru"][part(y)]} {day(y.date(), "ru")}'
def period(F, L):
    a, b = loc(F['first']), loc(F['last'])
    if L == 'uz': d = (f'{a.day}–{b.day}-{MON["uz"][b.month - 1]}' if a.month == b.month else f'{day(a.date(), "uz")} – {day(b.date(), "uz")}')
    else: d = (f'{a.day}–{b.day} {MON["ru"][b.month - 1]}' if a.month == b.month else f'{day(a.date(), "ru")} – {day(b.date(), "ru")}')
    return f'{d} | {PERN[L][F["per"]]}'
def cap1(s): return s[:1].upper() + s[1:]


# ── the analysis ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
UZ14 = {'tc', 'to', 'si', 'ji', 'sa', 'fe', 'na', 'an', 'qa', 'su', 'bu', 'nv', 'xo', 'qq'}


def facts(I):
    k, per, terr = I['kind'], I['per'], I['terr']; times = I['times']; cen = I['cen'] or []; csn = I.get('csn')
    F = dict(kind=k, per=per, terr=terr, run=I['run'], res=I.get('res', '0p1'), first=times[0], last=times[-1], n=len(times))
    if k == 'precip':   # the first step's interval starts one step earlier
        h = (dt.datetime.fromisoformat(times[1][:-1]) - dt.datetime.fromisoformat(times[0][:-1])).total_seconds() / 3600 if len(times) > 1 else 3
        F['first'] = (dt.datetime.fromisoformat(times[0][:-1]) - dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%MZ')
    keys = list(cen[0].keys()) if cen else []
    V = lambda key: np.array([c.get(key, np.nan) for c in cen], float)
    lt = [loc(x) for x in times]; night = np.array([x.hour < 7 for x in lt]); dayt = np.array([11 <= x.hour <= 17 for x in lt])
    if terr == 'uz':
        A = {}
        for a, ks in AREAS:
            ks = [x for x in ks if x in keys]
            if not ks or (k == 'fog' and a == 'mount'): continue
            M = np.vstack([V(x) for x in ks])
            if k == 'temp':
                lo = np.nanmin(M, 0); hi = np.nanmax(M, 0)
                A[a] = dict(min=float(np.nanmin(M)), max=float(np.nanmax(M)), tmin=times[int(np.nanargmin(lo))], tmax=times[int(np.nanargmax(hi))],
                            nmin=float(np.nanmin(M[:, night])) if night.any() else float(np.nanmin(M)), dmax=float(np.nanmax(M[:, dayt])) if dayt.any() else float(np.nanmax(M)))
            elif k == 'precip':
                tot = np.nansum(M, 1); S = np.vstack([np.array([s.get(x, 0) for s in csn], float) for x in ks]) if csn else np.zeros_like(M)
                wet = np.where(np.nanmax(M, 0) >= 0.1)[0]; pk = int(np.nanargmax(np.nanmax(M, 0)))
                A[a] = dict(sum=float(np.nanmax(tot)), snow=float(np.nanmax(np.nansum(np.minimum(S, M), 1))), peak=float(np.nanmax(M)), tpeak=times[pk],
                            start=times[int(wet[0])] if len(wet) else None, end=times[int(wet[-1])] if len(wet) else None)
            elif k == 'cloud':
                m = np.nanmean(M, 0); A[a] = dict(mean=float(np.nanmean(m)), min=float(np.nanmin(m)), max=float(np.nanmax(m)))
            else:   # fog: the visibility estimate (km)
                low = np.where(np.nanmin(M, 0) < 1.0)[0]
                A[a] = dict(vis=float(np.nanmin(M)), hours=int(round(len(low) * (F['n'] and (dt.datetime.fromisoformat(times[-1][:-1]) - dt.datetime.fromisoformat(times[0][:-1])).total_seconds() / 3600 / max(1, F['n'] - 1)))),
                            start=times[int(low[0])] if len(low) else None, end=times[int(low[-1])] if len(low) else None)
        F['areas'] = A
        # the country by day (all 14 centres): the daily mean of the warmest / coldest values, the cloud mean
        cent14 = [x for _, ks in AREAS[:6] for x in ks if x in keys]
        if cent14:
            M = np.vstack([V(x) for x in cent14]); byd = {}
            for i, x in enumerate(lt): byd.setdefault(x.date().isoformat(), []).append(i)
            if k == 'temp': F['days'] = {d: [float(np.nanmin(M[:, ii])), float(np.nanmax(M[:, ii]))] for d, ii in byd.items()}
            elif k == 'precip': F['days'] = {d: float(np.nanmax(np.nansum(M[:, ii], 1))) for d, ii in byd.items()}
            elif k == 'cloud': F['days'] = {d: float(np.nanmean(M[:, ii])) for d, ii in byd.items()}
            # Tashkent (the chart)
            if 'tc' in keys:
                tv = V('tc'); F['tash'] = {d: ([float(np.nanmin(tv[ii])), float(np.nanmax(tv[ii]))] if k == 'temp' else float(np.nansum(tv[ii])) if k == 'precip' else float(np.nanmean(tv[ii])))
                                           for d, ii in byd.items()}
        if k == 'fog' and I.get('ser'):
            s = np.asarray(I['ser'], float); i = int(np.nanargmax(s)); F['share'] = dict(max=float(s[i]), t=times[min(i, len(times) - 1)])
    else:
        names = I.get('names') or {}; F['names'] = {x: list(names[x]) for x in keys if x in names}
        vk = [x for x in keys if not x.startswith('ca:')]
        if k == 'temp' and vk:
            hi = max(vk, key=lambda x: np.nanmax(V(x))); lo = min(vk, key=lambda x: np.nanmin(V(x)))
            F['cities'] = dict(hot=[hi, float(np.nanmax(V(hi)))], cold=[lo, float(np.nanmin(V(lo)))])
        elif k == 'precip' and vk:
            tot = {x: float(np.nansum(V(x))) for x in vk}; F['cities'] = dict(wet=[[x, tot[x]] for x in sorted(vk, key=lambda x: -tot[x])[:3] if tot[x] >= 1])
        elif k == 'cloud' and vk:
            mn = {x: float(np.nanmean(V(x))) for x in vk}; c_, d_ = min(vk, key=mn.get), max(vk, key=mn.get); F['cities'] = dict(clear=[c_, mn[c_]], dull=[d_, mn[d_]])
        # the conclusion for Uzbekistan (the owner's agreement, 25.12.2026): the panel's 14 centres (Asia), else Tashkent
        uk = [x for x in keys if x.startswith('ca:') and x[3:] in UZ14] or [x for x in keys if x in ('Tashkent', 'ca:tc')]
        if uk:
            M = np.vstack([V(x) for x in uk]); tk = 'ca:tc' if 'ca:tc' in uk else 'Tashkent' if 'Tashkent' in uk else None
            if k == 'temp': F['uzc'] = dict(n=len(uk), min=float(np.nanmin(M)), max=float(np.nanmax(M)), tash=[float(np.nanmin(V(tk))), float(np.nanmax(V(tk)))] if tk else None)
            elif k == 'precip':
                tot = np.nansum(M, 1); i = int(np.nanargmax(tot)); F['uzc'] = dict(n=len(uk), max=float(tot[i]), where=uk[i], wet=int(np.sum(tot >= 1)))
            elif k == 'cloud': F['uzc'] = dict(n=len(uk), mean=float(np.nanmean(M)))
        if terr == 'asia':
            ca = [x for x in keys if x.startswith('ca:')]
            if ca and k == 'temp': F['ca'] = dict(tash=[float(np.nanmin(V('ca:tc'))), float(np.nanmax(V('ca:tc')))] if 'ca:tc' in ca else None)
        R = {}
        for r, s in (I.get('regs') or {}).items():
            s = np.asarray(s, float); q = max(1, len(s) // 7)
            R[r] = dict(sum=float(np.nansum(s))) if k == 'precip' else dict(first=float(np.nanmean(s[:q])), last=float(np.nanmean(s[-q:])), min=float(np.nanmin(s)), max=float(np.nanmax(s)), mean=float(np.nanmean(s)))
        F['regions'] = R
    if per == '14d' and I.get('ser') and len(I['ser']) > 8:
        s = np.asarray(I['ser'], float); h2 = len(s) // 2
        F['weeks'] = [float(np.nansum(s[:h2])), float(np.nansum(s[h2:]))] if k == 'precip' else [float(np.nanmean(s[:h2])), float(np.nanmean(s[h2:]))]
        if I.get('unc'): F['unc'] = I['unc']
    return F


# ── the writing ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _trend(F):
    """the country's daytime warmth: the change from the first to the last full day (°C), and the day of the sharpest step"""
    D = F.get('days') or {}; ds = sorted(D)
    if len(ds) < 2: return 0, None, 0
    ds = ds[1:] if len(ds) > 2 else ds          # the first day is often partial
    hi = [D[d][1] for d in ds]; steps = [(ds[i + 1], hi[i + 1] - hi[i]) for i in range(len(ds) - 1)]
    d_, c_ = max(steps, key=lambda x: abs(x[1])) if steps else (None, 0)
    return hi[-1] - hi[0], d_, c_


def _precip_type(a, L):
    s = a['snow'] / max(a['sum'], 1e-6)
    if s >= 0.6: return 'qor' if L == 'uz' else 'снег'
    if s >= 0.25: return 'qor aralash yomg‘ir' if L == 'uz' else 'дождь со снегом'
    return 'yomg‘ir' if L == 'uz' else 'дождь'


def _intensity(v, L):
    if v < 1: return 'juda kuchsiz' if L == 'uz' else 'очень слабые'
    if v < 3: return 'kuchsiz' if L == 'uz' else 'слабые'
    if v < 10: return 'o‘rtacha' if L == 'uz' else 'умеренные'
    return 'sezilarli' if L == 'uz' else 'значительные'


def headline(F, L):
    k, A = F['kind'], F.get('areas') or {}
    if F['terr'] != 'uz': return _headline_world(F, L)
    if k == 'temp':
        tot, d_, c_ = _trend(F)
        spread = (max(a['max'] for a in A.values()) - min(a['min'] for a in A.values())) if A else 0
        late = F['per'] in ('7d', '14d')
        if tot >= 4: return ('Hafta oxirida havo harorati ko‘tariladi' if late else 'Kelgusi kunlarda havo iliydi') if L == 'uz' else ('К концу недели потеплеет' if late else 'В ближайшие дни потеплеет')
        if tot <= -4: return ('Hafta davomida havo soviydi' if late else 'Kelgusi kunlarda havo soviydi') if L == 'uz' else ('В течение недели похолодает' if late else 'В ближайшие дни похолодает')
        H = {a: x for a, x in A.items() if a != 'mount'} or A; dhi = max(x['dmax'] for x in H.values()); nlo = min(x['nmin'] for x in H.values())
        if nlo <= -8 and dhi <= 3: return 'O‘zbekistonda sovuq havo saqlanib qoladi' if L == 'uz' else 'В Узбекистане сохранится морозная погода'
        if nlo <= -5 and dhi >= 6: return 'Kunduzi iliq, tunlari sovuq bo‘ladi' if L == 'uz' else 'Днём тепло, ночью морозно'
        if spread >= 22: return 'Hududlar o‘rtasida harorat farqi katta bo‘ladi' if L == 'uz' else 'Сохранится большой контраст температур между регионами'
        return 'Havo harorati deyarli o‘zgarmaydi' if L == 'uz' else 'Температура почти не изменится'
    if k == 'precip':
        wet = sorted([a for a in A if A[a]['sum'] >= 0.3], key=lambda a: -A[a]['sum'])
        if not wet: return 'Respublikaning katta qismida quruq ob-havo davom etadi' if L == 'uz' else 'В большинстве районов сохранится сухая погода'
        top = wet[0]; t_ = _precip_type(A[top], L); v = A[top]['sum']
        if len(wet) >= 5: return (f'Respublikaning ko‘p hududlarida {t_} yog‘ishi kutilmoqda' if L == 'uz' else cap1(f'{t_} ожидается в большинстве районов'))
        if v < 3: return (f'{cap1(AL["uz"][top])} kuchsiz yog‘ingarchilik kutilmoqda' if L == 'uz' else f'{cap1(AL["ru"][top])} ожидаются слабые осадки')
        return (f'{cap1(AL["uz"][top])} {t_} yog‘ishi kutilmoqda' if L == 'uz' else f'{cap1(AL["ru"][top])} ожидается {t_}')
    if k == 'cloud':
        m = np.mean([a['mean'] for a in A.values()]) if A else 50
        D = F.get('days') or {}; ds = sorted(D)
        if len(ds) > 2 and D[ds[-1]] - D[ds[1]] >= 25: return 'Bulutlilik asta-sekin ortadi' if L == 'uz' else 'Облачность постепенно увеличится'
        if len(ds) > 2 and D[ds[1]] - D[ds[-1]] >= 25: return 'Bulutlilik kamayib, havo ochiladi' if L == 'uz' else 'Облачность уменьшится, прояснится'
        if m < 30: return 'Asosan ochiq havo kutilmoqda' if L == 'uz' else 'Ожидается преимущественно ясная погода'
        if m > 70: return 'Bulutli havo ustunlik qiladi' if L == 'uz' else 'Будет преобладать облачная погода'
        return 'O‘zgaruvchan bulutli havo kutilmoqda' if L == 'uz' else 'Ожидается переменная облачность'
    if k == 'fog':
        fg = [a for a in A if A[a]['hours']]
        if not fg: return 'Tuman ehtimoli past' if L == 'uz' else 'Вероятность тумана низкая'
        w = max(fg, key=lambda a: A[a]['hours'])
        return (f'{cap1(AL["uz"][w])} ko‘rinish pasayishi mumkin' if L == 'uz' else f'{cap1(AL["ru"][w])} возможно ухудшение видимости')
    return ''


def _headline_world(F, L):
    k, R, C = F['kind'], F.get('regions') or {}, F.get('cities') or {}; terr = F['terr']
    if k == 'temp' and R:
        up = [r for r, x in R.items() if x['last'] - x['first'] >= 3]; dn = [r for r, x in R.items() if x['first'] - x['last'] >= 3]
        if terr == 'asia' and 'ac' in dn: return 'Markaziy Osiyoda sovuq havo ta’siri kuchayadi' if L == 'uz' else 'В Центральной Азии усилится влияние холода'
        if terr == 'asia' and 'ac' in up: return 'Markaziy Osiyoda havo iliydi' if L == 'uz' else 'В Центральной Азии потеплеет'
        if len(dn) > len(R) / 2: return (f'{TERR["uz"][terr]}ning ko‘p qismida havo soviydi' if L == 'uz' else f'{"На большей части мира" if terr == "world" else "В большей части " + {"europe": "Европы", "asia": "Азии"}[terr]} похолодает')
        if len(up) > len(R) / 2: return (f'{TERR["uz"][terr]}ning ko‘p qismida havo iliydi' if L == 'uz' else f'{"На большей части мира" if terr == "world" else "В большей части " + {"europe": "Европы", "asia": "Азии"}[terr]} потеплеет')
        if dn and not up: r = max(dn, key=lambda r: R[r]['first'] - R[r]['last']); return f'{cap1(REGL["uz"][r])} havo soviydi' if L == 'uz' else f'{cap1(REGL["ru"][r])} похолодает'
        if up and not dn: r = max(up, key=lambda r: R[r]['last'] - R[r]['first']); return f'{cap1(REGL["uz"][r])} havo iliydi' if L == 'uz' else f'{cap1(REGL["ru"][r])} потеплеет'
        if up and dn: return (f'{TERR["uz"][terr]}da haroratning keskin hududiy tafovuti kuzatiladi' if L == 'uz' else f'{"В мире" if terr == "world" else "В " + {"europe": "Европе", "asia": "Азии"}[terr]} — резкий контраст температур между регионами')
        return (f'{TERR["uz"][terr]}da harorat katta o‘zgarmaydi' if L == 'uz' else f'{"В мире" if terr == "world" else "В " + {"europe": "Европе", "asia": "Азии"}[terr]} температура существенно не изменится')
    if k == 'precip':
        top = max(R, key=lambda r: R[r]['sum']) if R else None
        if top: return (f'Eng ko‘p yog‘ingarchilik {REGL["uz"][top]} kutilmoqda' if L == 'uz' else f'Больше всего осадков ожидается {REGL["ru"][top]}')
        return 'Yog‘ingarchilik hududlar bo‘yicha notekis taqsimlanadi' if L == 'uz' else 'Осадки распределятся неравномерно'
    if k == 'cloud':
        m = np.mean([x['mean'] for x in R.values()]) if R else 50
        return ('Bulutli havo ustunlik qiladi' if L == 'uz' else 'Будет преобладать облачность') if m > 65 else ('Ko‘p hududlarda o‘zgaruvchan bulutlilik' if L == 'uz' else 'Во многих регионах переменная облачность')
    return ''


def summary(F, L):
    """one or two short sentences: what, where, when, how it changes — not the headline again"""
    k, A, per = F['kind'], F.get('areas') or {}, F['per']; S = SUTKA[L][per]
    if F['terr'] != 'uz': return _summary_world(F, L)
    if k == 'temp' and A:
        H = {a: x for a, x in A.items() if a != 'mount'} or A   # the inhabited areas; the mountains are told apart
        nmin = min(a['nmin'] for a in H.values()); nmax = max(a['nmin'] for a in H.values()); dmin = min(a['dmax'] for a in H.values()); dmax = max(a['dmax'] for a in H.values())
        s1 = (f'Kelgusi {S} davomida tungi harorat {RNG(nmin, nmax)}, kunduzgi harorat {RNG(dmin, dmax)} atrofida bo‘ladi.' if L == 'uz'
              else f'{NEAR[per]} ночью ожидается {RNG(nmin, nmax)}, днём — {RNG(dmin, dmax)}.')
        tot, d_, c_ = _trend(F); s2 = ''
        if d_ and abs(c_) >= 3:
            s2 = (f' {day(d_, "uz")} kuni kunduzgi harorat taxminan {abs(round(c_))} darajaga {"ko‘tariladi" if c_ > 0 else "pasayadi"}.' if L == 'uz'
                  else f' {cap1(day(d_, "ru"))} дневная температура {"повысится" if c_ > 0 else "понизится"} примерно на {abs(round(c_))}°.')
        elif max(a['nmin'] for a in H.values()) < 0:
            s2 = ' Tunlari butun respublikada sovuq bo‘ladi.' if L == 'uz' else ' Ночью мороз ожидается по всей республике.'
        return s1 + s2
    if k == 'precip' and A:
        wet = [a for a in A if A[a]['sum'] >= 0.3]; dry = [a for a in A if a not in wet]
        if not wet: return (f'Kelgusi {S} davomida respublika bo‘ylab sezilarli yog‘ingarchilik kutilmaydi.' if L == 'uz' else f'{NEAR[per]} существенных осадков по республике не ожидается.')
        names = ', '.join(AL[L][a] for a in wet[:3]) if L == 'ru' else ', '.join(AL['uz'][a] for a in wet[:3])
        top = max(wet, key=lambda a: A[a]['sum']); inten = _intensity(A[top]['sum'], L); t_ = _precip_type(A[top], L)
        if len(dry) >= len(wet):
            return (f'Kelgusi {S} davomida respublikaning aksariyat hududlarida quruq ob-havo saqlanib qoladi. {cap1(names)} ayrim vaqtlarda {inten} yog‘ingarchilik ({t_}) bo‘lishi mumkin.' if L == 'uz'
                    else f'{NEAR[per]} на большей части республики сохранится сухая погода. {cap1(names)} временами возможны {inten} осадки ({t_}).')
        return (f'Kelgusi {S} davomida respublikaning ko‘p hududlarida yog‘ingarchilik kutilmoqda, asosan {t_}. Eng ko‘p yog‘in {AL["uz"][top]} bo‘ladi.' if L == 'uz'
                else f'{NEAR[per]} осадки ожидаются в большинстве районов, преимущественно {t_}. Больше всего осадков — {AL["ru"][top]}.')
    if k == 'cloud' and A:
        cl = max(A, key=lambda a: A[a]['mean']); op = min(A, key=lambda a: A[a]['mean'])
        return (f'Kelgusi {S} davomida eng bulutli havo {AL["uz"][cl]}, eng ochiq havo {AL["uz"][op]} kutilmoqda.' if L == 'uz'
                else f'{NEAR[per]} облачнее всего будет {AL["ru"][cl]}, яснее всего — {AL["ru"][op]}.')
    if k == 'fog' and A:
        fg = [a for a in A if A[a]['hours']]
        if not fg: return 'Hisob-kitoblarga ko‘ra, viloyat markazlarida ko‘rinish 1 km dan pasaymaydi.' if L == 'uz' else 'По расчёту видимость в областных центрах не опустится ниже 1 км.'
        names = ', '.join(AL[L][a] for a in fg[:3])
        return (f'Tunda va ertalab {names} ko‘rinish pasayishi mumkin. Kunduzi ko‘rinish yaxshilanadi.' if L == 'uz'
                else f'Ночью и утром {names} возможно ухудшение видимости. Днём видимость улучшится.')
    return ''


def _summary_world(F, L):
    k, R, terr = F['kind'], F.get('regions') or {}, F['terr']
    if k == 'temp' and R:
        up = [r for r, x in R.items() if x['last'] - x['first'] >= 3]; dn = [r for r, x in R.items() if x['first'] - x['last'] >= 3]
        p = []
        if dn: p.append(f'{", ".join(REGL[L][r] for r in dn[:2])} havo soviydi' if L == 'uz' else f'{", ".join(REGL[L][r] for r in dn[:2])} похолодает')
        if up: p.append(f'{", ".join(REGL[L][r] for r in up[:2])} esa iliydi' if L == 'uz' else f'{", ".join(REGL[L][r] for r in up[:2])}, напротив, потеплеет')
        cold = min(R, key=lambda r: R[r]['mean']); warm = max(R, key=lambda r: R[r]['mean'])
        s2 = (f'O‘rtacha eng sovuq hudud — {REGN["uz"][cold]} ({TC(R[cold]["mean"])}), eng issiq hudud — {REGN["uz"][warm]} ({TC(R[warm]["mean"])}).' if L == 'uz'
              else f'Холоднее всего в среднем — {REGN["ru"][cold]} ({TC(R[cold]["mean"])}), теплее всего — {REGN["ru"][warm]} ({TC(R[warm]["mean"])}).')
        if p and up and dn: return cap1(('Hafta davomida ' if L == 'uz' else 'В течение недели ') + ('; '.join(p))) + '. ' + s2   # one-sided changes are already the headline
        return s2
    if k == 'precip' and R:
        top = max(R, key=lambda r: R[r]['sum']); dry = [r for r, x in R.items() if x['sum'] < 2 and r != top]
        if dry: return (f'{cap1(", ".join(REGL["uz"][r] for r in dry[:2]))} hafta davomida deyarli yog‘ingarchilik bo‘lmaydi.' if L == 'uz'
                        else f'{cap1(", ".join(REGL["ru"][r] for r in dry[:2]))} осадков почти не будет.')
    return ''


def keypoint(F, L):
    """the key point (the blockquote): the most important event with its numbers in bold"""
    k, A = F['kind'], F.get('areas') or {}
    if F['terr'] != 'uz': return _key_world(F, L)
    if k == 'temp' and A:
        H = {a: x for a, x in A.items() if a != 'mount'} or A
        c = min(H, key=lambda a: H[a]['min']); w = max(H, key=lambda a: H[a]['max'])
        q = (f'Eng sovuq havo {AL["uz"][c]} — {when(A[c]["tmin"], "uz")} <b>{TC(A[c]["min"])}</b> gacha. Eng iliq havo {AL["uz"][w]} kutiladi: <b>{TC(A[w]["max"])}</b> gacha.' if L == 'uz'
             else f'Холоднее всего будет {AL["ru"][c]} — {when(A[c]["tmin"], "ru")} до <b>{TC(A[c]["min"])}</b>. Теплее всего — {AL["ru"][w]}: до <b>{TC(A[w]["max"])}</b>.')
        if 'mount' in A and A['mount']['min'] <= A[c]['min'] - 4:
            q += (f' Tog‘larda tunda <b>{TC(A["mount"]["min"])}</b> gacha sovuq bo‘ladi.' if L == 'uz' else f' В горах ночью до <b>{TC(A["mount"]["min"])}</b>.')
        if F.get('weeks'):
            w1, w2 = F['weeks']; q += (f' Toshkentda o‘rtacha harorat: 1-haftada <b>{TC(w1)}</b>, 2-haftada <b>{TC(w2)}</b>.' if L == 'uz' else f' Средняя температура в Ташкенте: 1-я неделя <b>{TC(w1)}</b>, 2-я неделя <b>{TC(w2)}</b>.')
        return q
    if k == 'precip' and A:
        wet = [a for a in A if A[a]['sum'] >= 0.3]
        if not wet: return ('Hisob bo‘yicha yog‘in miqdori barcha hududlarda <b>0,3 mm</b> dan kam.' if L == 'uz' else 'По расчёту количество осадков во всех районах меньше <b>0,3 мм</b>.')
        top = max(wet, key=lambda a: A[a]['sum']); a = A[top]
        st = min(A[x]['start'] for x in wet if A[x]['start']); en = max(A[x]['end'] for x in wet if A[x]['end'])
        q = (f'Yog‘ingarchilik asosan {from_to(st, en, "uz")} kutilmoqda. {cap1(AL["uz"][top])} yog‘inning umumiy miqdori <b>{MM(a["sum"], "uz")}</b> gacha yetishi mumkin.' if L == 'uz'
             else f'Осадки ожидаются в основном {from_to(st, en, "ru")}. {cap1(AL["ru"][top])} их сумма может достичь <b>{MM(a["sum"], "ru")}</b>.')
        if a['snow'] >= 0.3: q += (f' Shundan <b>{MM(a["snow"], "uz")}</b> — qor (suv ekvivalenti).' if L == 'uz' else f' Из них <b>{MM(a["snow"], "ru")}</b> — снег (в пересчёте на воду).')
        if F.get('weeks'):
            w1, w2 = F['weeks']; q += (f' Toshkentda: 1-haftada <b>{MM(w1, "uz")}</b>, 2-haftada <b>{MM(w2, "uz")}</b>.' if L == 'uz' else f' В Ташкенте: 1-я неделя <b>{MM(w1, "ru")}</b>, 2-я неделя <b>{MM(w2, "ru")}</b>.')
        return q
    if k == 'cloud' and A:
        D = F.get('days') or {}; ds = sorted(D)[1:] or sorted(D)
        if len(ds) >= 2:
            c_, o_ = min(ds, key=D.get), max(ds, key=D.get)
            return (f'Eng ochiq kun — {day(c_, "uz")} (bulutlilik o‘rtacha <b>{PC(D[c_])}</b>), eng bulutli kun — {day(o_, "uz")} (<b>{PC(D[o_])}</b>).' if L == 'uz'
                    else f'Самый ясный день — {day(c_, "ru")} (облачность в среднем <b>{PC(D[c_])}</b>), самый облачный — {day(o_, "ru")} (<b>{PC(D[o_])}</b>).')
        return ''
    if k == 'fog' and A:
        fg = [a for a in A if A[a]['hours']]
        if not fg:
            sh = F.get('share')
            if sh and sh['max'] >= 5: return (f'Ko‘rinish eng ko‘p pasayadigan payt — {when(sh["t"], "uz")}: hududning <b>{PC(sh["max"])}</b> qismida ko‘rinish 5 km dan kam bo‘lishi mumkin.' if L == 'uz'
                                              else f'Сильнее всего видимость снизится {when(sh["t"], "ru")}: на <b>{PC(sh["max"])}</b> территории — менее 5 км.')
            return ''
        w = max(fg, key=lambda a: A[a]['hours']); a = A[w]
        vis = ('500 m dan kam' if L == 'uz' else 'менее 500 м') if a['vis'] < 0.5 else ('1 km dan kam' if L == 'uz' else 'менее 1 км')
        return (f'Eng noqulay davr — {from_to(a["start"], a["end"], "uz")}: {AL["uz"][w]} ko‘rinish {vis} bo‘lishi mumkin, jami taxminan <b>{a["hours"]} soat</b>.' if L == 'uz'
                else f'Наиболее неблагоприятный период — {from_to(a["start"], a["end"], "ru")}: {AL["ru"][w]} видимость может быть {vis}, в сумме около <b>{a["hours"]} ч</b>.')
    return ''


def _key_world(F, L):
    k, C, N = F['kind'], F.get('cities') or {}, F.get('names') or {}
    nm = lambda key: (N.get(key) or [key, key])[0 if L == 'uz' else 1]
    if k == 'temp' and C:
        q = (f'Eng issiq joy — {nm(C["hot"][0])}: <b>{TC(C["hot"][1])}</b> gacha; eng sovuq joy — {nm(C["cold"][0])}: <b>{TC(C["cold"][1])}</b> gacha.' if L == 'uz'
             else f'Самое тёплое место — {nm(C["hot"][0])}: до <b>{TC(C["hot"][1])}</b>; самое холодное — {nm(C["cold"][0])}: до <b>{TC(C["cold"][1])}</b>.')
        ca = (F.get('ca') or {}).get('tash')
        if ca: q += (f' Toshkentda harorat <b>{TC(ca[0])}</b> dan <b>{TC(ca[1])}</b> gacha.' if L == 'uz' else f' В Ташкенте — от <b>{TC(ca[0])}</b> до <b>{TC(ca[1])}</b>.')
        return q
    if k == 'precip' and C.get('wet'):
        return ('Hafta davomida eng ko‘p yog‘in: ' if L == 'uz' else 'Больше всего осадков за неделю: ') + ', '.join(f'{nm(a)} — <b>{MM(b, L)}</b>' for a, b in C['wet']) + '.'
    if k == 'cloud' and C:
        return (f'Eng ochiq havo — {nm(C["clear"][0])} (o‘rtacha <b>{PC(C["clear"][1])}</b>), eng bulutli — {nm(C["dull"][0])} (<b>{PC(C["dull"][1])}</b>).' if L == 'uz'
                else f'Яснее всего — {nm(C["clear"][0])} (в среднем <b>{PC(C["clear"][1])}</b>), облачнее всего — {nm(C["dull"][0])} (<b>{PC(C["dull"][1])}</b>).')
    return ''


def regions(F, L, short=False):
    """the areas, every one once (Uzbekistan); the most telling big regions (world)"""
    k, A = F['kind'], F.get('areas') or {}; out = []
    if F['terr'] == 'uz':
        names = AS[L] if short else AN[L]; quiet = []
        for a, _ in AREAS:
            if a not in A: continue
            x = A[a]
            if (k == 'precip' and x['sum'] < 0.1) or (k == 'fog' and not x['hours']): quiet.append(names[a]); continue
            if k == 'temp': v = RNG(x['min'], x['max'])
            elif k == 'precip': v = ('yog‘ingarchiliksiz' if L == 'uz' else 'без осадков') if x['sum'] < 0.1 else (f'{MM(x["sum"], L)} gacha' if L == 'uz' else f'до {MM(x["sum"], L)}') + (f' ({_precip_type(x, L)})' if x['sum'] >= 0.3 else '')
            elif k == 'cloud': v = PC(x['mean'])
            else: v = (f'{x["hours"]} soat, ko‘rinish 1 km dan kam' if L == 'uz' else f'{x["hours"]} ч видимость менее 1 км') if x['hours'] else ('ko‘rinish yaxshi' if L == 'uz' else 'видимость хорошая')
            out.append(f'• {names[a]} — {v}')
        if quiet: out.append(f'• {", ".join(quiet)} — ' + (('yog‘ingarchiliksiz' if L == 'uz' else 'без осадков') if k == 'precip' else ('ko‘rinish yaxshi' if L == 'uz' else 'видимость хорошая')))
        return out
    R = F.get('regions') or {}
    if k == 'temp':
        sel = sorted(R, key=lambda r: -abs(R[r]['last'] - R[r]['first']))[:4]
        for r in sel:
            x = R[r]; d = x['last'] - x['first']
            tag = (' (isish)' if L == 'uz' else ' (потепление)') if d >= 3 else (' (sovish)' if L == 'uz' else ' (похолодание)') if d <= -3 else ''
            out.append(f'• {REGN[L][r]} — {RNG(x["min"], x["max"])}{tag}')
    elif k == 'precip':
        for r in sorted(R, key=lambda r: -R[r]['sum'])[:4]: out.append(f'• {REGN[L][r]} — {MM(R[r]["sum"], L)}')
    else:
        for r in sorted(R, key=lambda r: R[r]['mean'])[:4]: out.append(f'• {REGN[L][r]} — {PC(R[r]["mean"])}')
    return out


def regions_line(F, L):
    """the regions in one line (a long bilingual caption): «Markaz 0,6 · Janub 1,1 · Tog‘lar 1,8 mm; boshqa hududlarda yog‘insiz»"""
    k, A = F['kind'], F.get('areas') or {}
    if F['terr'] != 'uz' or not A: return ' · '.join(x[2:] for x in regions(F, L, True))
    parts, quiet = [], []
    for a, _ in AREAS:
        if a not in A: continue
        x = A[a]
        if k == 'temp': parts.append(f'{AS[L][a]} {RNG(x["min"], x["max"])[:-2]}')
        elif k == 'precip':
            if x['sum'] < 0.1: quiet.append(a); continue
            parts.append(f'{AS[L][a]} {MM(x["sum"], L)}')
        elif k == 'cloud': parts.append(f'{AS[L][a]} {PC(x["mean"])}')
        else:
            if not x['hours']: quiet.append(a); continue
            parts.append(f'{AS[L][a]} {x["hours"]} {"soat" if L == "uz" else "ч"}')
    tail = ''
    if quiet and parts: tail = ('; boshqa hududlarda yog‘insiz' if L == 'uz' else '; в остальных районах без осадков') if k == 'precip' else ('; boshqa hududlarda ko‘rinish yaxshi' if L == 'uz' else '; в остальных районах видимость хорошая')
    elif quiet: return ('Barcha hududlarda yog‘insiz' if L == 'uz' else 'Во всех районах без осадков') if k == 'precip' else ''
    return ' · '.join(parts) + (' °C' if k == 'temp' else '') + tail


def write(F, L, tier=0):
    """tier 0 everything · 1 the regions short · 2 + one summary sentence · 3 the regions in one line · 4 without regions · 5 headline, period, key point"""
    res = '0,1°' if F.get('res') == '0p1' else '0,25°'
    out = [f'{ICON[F["kind"]]} <b>{headline(F, L)}</b>\n{period(F, L)}']
    if F['per'] == '14d': out[-1] += (' · 7-kundan keyin noaniqlik yuqori' if L == 'uz' else ' · после 7-го дня неопределённость выше')
    s = summary(F, L)
    if tier >= 2 and s: s = s.split('. ')[0].rstrip('.') + '.'
    if s and tier < 5: out.append(s)
    q = keypoint(F, L)
    if q: out.append(f'<blockquote>{q}</blockquote>')
    u = uz_line(F, L)
    if u and tier < 5: out.append(u)
    if tier < 3:
        rg = regions(F, L, short=tier >= 1)
        if rg: out.append(('<b>Hududlar bo‘yicha:</b>' if L == 'uz' else '<b>По регионам:</b>') + '\n' + '\n'.join(rg))
    elif tier == 3:
        rl = regions_line(F, L)
        if rl: out.append(('<b>Hududlar:</b> ' if L == 'uz' else '<b>Регионы:</b> ') + rl + '.')
    if F['kind'] == 'fog': out.append('<i>Ko‘rinish — model ma’lumotlari bo‘yicha diagnostik baho, kuzatuv emas.</i>' if L == 'uz' else '<i>Видимость — диагностическая оценка по данным модели, не наблюдение.</i>')
    out.append(f'<i>{"Manba" if L == "uz" else "Источник"}: ECMWF IFS {res}</i>')
    return '\n\n'.join(out)


def uz_line(F, L):
    """the world films: what the week means for Uzbekistan — the conclusion under the post (the owner, 25.12.2026)"""
    U = F.get('uzc'); k = F['kind']
    if not U or F['terr'] == 'uz': return ''
    sg = lambda v: ('+' if round(v) > 0 else '−' if round(v) < 0 else '') + str(abs(round(v)))
    nm = lambda key: (F.get('names', {}).get(key) or [key, key])[0 if L == 'uz' else 1]
    h = '🇺🇿 <b>O‘zbekistonda:</b> ' if L == 'uz' else '🇺🇿 <b>В Узбекистане:</b> '
    if k == 'temp':
        if U['n'] > 1:
            t = (f'markazlarda harorat {sg(U["min"])}°C dan {sg(U["max"])}°C gacha' if L == 'uz' else f'в центрах областей от {sg(U["min"])} до {sg(U["max"])} °C')
            if U.get('tash'): t += (f', Toshkentda {sg(U["tash"][0])}…{sg(U["tash"][1])}°C' if L == 'uz' else f', в Ташкенте {sg(U["tash"][0])}…{sg(U["tash"][1])} °C')
        else:
            t = (f'Toshkentda harorat {sg(U["tash"][0])}°C dan {sg(U["tash"][1])}°C gacha' if L == 'uz' else f'в Ташкенте от {sg(U["tash"][0])} до {sg(U["tash"][1])} °C')
        return h + t + '.'
    if k == 'precip':
        if U['max'] < 1: return h + ('hafta davomida sezilarli yog‘in kutilmaydi.' if L == 'uz' else 'заметных осадков за неделю не ожидается.')
        v = f'{U["max"]:.1f}'.replace('.', ',') if U['max'] < 10 else f'{U["max"]:.0f}'
        return h + (f'eng ko‘p yog‘in — {nm(U["where"])}, <b>{v} mm</b>' if L == 'uz' else f'больше всего осадков — {nm(U["where"])}, <b>{v} мм</b>') + \
            ((f'; 1 mm dan ortiq yog‘in {U["wet"]} ta markazda.' if L == 'uz' else f'; больше 1 мм — в {U["wet"]} центрах из {U["n"]}.') if U['n'] > 1 else '.')
    if k == 'cloud':
        m = U['mean']; w = ('asosan ochiq' if m < 30 else 'o‘zgaruvchan bulutli' if m < 70 else 'asosan bulutli') if L == 'uz' else ('преимущественно ясно' if m < 30 else 'переменная облачность' if m < 70 else 'преимущественно облачно')
        return h + (f'hafta davomida {w} (o‘rtacha {m:.0f} %).' if L == 'uz' else f'в течение недели {w} (в среднем {m:.0f} %).')
    return ''


def tglen(h): return len(html.unescape(re.sub(r'<[^>]+>', '', h)).encode('utf-16-le')) // 2


def compose(F):
    for tier in range(6):
        c = write(F, 'uz', tier) + '\n\n' + write(F, 'ru', tier) + '\n\n' + FOOT
        if tglen(c) <= 1024 and not check(F, c): return c
    return neutral(F)


def compose_one(F, L):
    for tier in range(6):
        c = write(F, L, tier) + '\n\n' + FOOT
        if tglen(c) <= 1024 and not check(F, c): return c
    return neutral(F, L)


def neutral(F, L=None):
    """the fallback: only the checked model values, no wording to go wrong"""
    def one(L):
        res = '0,1°' if F.get('res') == '0p1' else '0,25°'
        return f'{ICON[F["kind"]]} <b>{TERR[L][F["terr"]]}</b>\n{period(F, L)}\n\n' + '\n'.join(regions(F, L, short=True)[:7]) + f'\n\n<i>{"Manba" if L == "uz" else "Источник"}: ECMWF IFS {res}</i>'
    return (one(L) if L else one('uz') + '\n\n' + one('ru')) + '\n\n' + FOOT


def check(F, cap):
    """the quality control (the brief, §6)"""
    bad = []
    if tglen(cap) > 1024: bad.append(f'length {tglen(cap)}')
    for tag in ('b', 'i', 'blockquote'):
        if cap.count(f'<{tag}>') != cap.count(f'</{tag}>'): bad.append(f'unbalanced <{tag}>')
    if '▪' in cap or '■' in cap: bad.append('black squares')
    if re.search(BANNED, cap, re.I): bad.append('a word or cause the data do not support')
    if re.search(r'(hisob|прогон) \d', cap): bad.append('the run under the post')
    if F['per'] == '14d' and not re.search(r'noaniqlik|неопредел', cap): bad.append('the long range without its uncertainty')
    # every number with a unit must come from the facts (or be a threshold the text names)
    nums = {0.1, 0.3, 0.5, 1, 7}
    def walk(x):
        if isinstance(x, dict): [walk(v) for v in x.values()]
        elif isinstance(x, (list, tuple)): [walk(v) for v in x]
        elif isinstance(x, (int, float)) and not isinstance(x, bool): nums.update({int(round(x)), abs(int(round(x))), round(abs(x), 1), round(abs(x))})
    walk(F)
    tot, d_, c_ = _trend(F) if F['terr'] == 'uz' and F['kind'] == 'temp' else (0, None, 0); nums.add(abs(round(c_)))
    for m in re.finditer(r'([+−]?)(\d+(?:,\d)?)(?:…[+−]?(\d+))?\s?(°C|°| mm| мм|%| soat| ч)(?![a-zа-яё‘])', re.sub(r'ECMWF IFS [\d,]+°', '', cap)):
        for g in (m.group(2), m.group(3)):
            if g is None: continue
            v = float(g.replace(',', '.'))
            if v not in nums and round(v) not in nums: bad.append(f'number {m.group(0)} not in the facts')
    parts = cap.split('\n\n📣')[0]
    if F['terr'] and '<blockquote>' in parts:
        qs = re.findall(r'<blockquote>(.*?)</blockquote>', parts, re.S)
        if len(qs) == 2 and sorted(re.findall(r'<b>([^<]*)</b>', qs[0].replace(' gacha', ''))) != sorted(re.findall(r'<b>([^<]*)</b>', qs[1])):
            n0 = sorted(re.findall(r'\d+(?:,\d)?', ' '.join(re.findall(r'<b>([^<]*)</b>', qs[0])))); n1 = sorted(re.findall(r'\d+(?:,\d)?', ' '.join(re.findall(r'<b>([^<]*)</b>', qs[1]))))
            if n0 != n1: bad.append('uz and ru key numbers differ')
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', re.sub(r'<[^>]+>', '', cap)) if len(s.strip()) > 25]
    if len(sents) != len(set(sents)): bad.append('a sentence repeated')
    for L in ('uz', 'ru'):
        if headline(F, L) not in cap and (L == 'uz' or '\n\n' in cap): pass
    return bad
