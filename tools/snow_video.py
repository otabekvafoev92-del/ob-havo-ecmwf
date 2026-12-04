"""«Qor qachon yog‘adi?» — when snow may fall in Uzbekistan in the next 7 days, from two world forecasts at each place:
  ECMWF ENS (the European centre's 51-member ensemble, our own export site/hr/UZ_live.*: chance of precipitation and temperature by hour)
  MET Norway (yr.no, api.met.no locationforecast; its Asia forecast is built on ECMWF HRES, with its own post-processing)
Snow is counted where precipitation is likely with the air at +1° or colder. The video (vertical, voiced, uz and ru) explains what snow needs,
shows today's temperature against it, the 7 days by place, and the nearest likely snowfall.
Usage: python3 tools/snow_video.py OUTDIR [--fake]  → OUTDIR/snow_<lang>.mp4, OUTDIR/snow.json"""
import json, math, pathlib, sys, time, datetime as dt
import numpy as np, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
SITE = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf'
UA = {'User-Agent': 'osmon-obhavo/1.0 github.com/otabekvafoev92-del/ob-havo-ecmwf'}  # MET Norway asks for an identifying User-Agent
PLACES = [('Toshkent', 'Ташкент', 41.311, 69.279), ('Chimyon (tog‘)', 'Чимган (горы)', 41.53, 70.03), ('Samarqand', 'Самарканд', 39.655, 66.976),
          ('Farg‘ona', 'Фергана', 40.384, 71.784), ('Namangan', 'Наманган', 40.998, 71.673), ('Jizzax', 'Джизак', 40.116, 67.842),
          ('Qarshi', 'Карши', 38.861, 65.79), ('Buxoro', 'Бухара', 39.768, 64.421), ('Nukus', 'Нукус', 42.461, 59.611)]
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MO = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
      'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
SNOW_T = 1.0


def tz_now():
    return dt.datetime.utcnow() + dt.timedelta(hours=5)


def ecmwf():
    """{place index: {date: (snow chance %, tmin, tmax)}} from the site's ECMWF ENS hourly export of Uzbekistan."""
    M = requests.get(f'{SITE}/prob/hr/UZ_live.json', timeout=60).json(); B = np.frombuffer(requests.get(f'{SITE}/prob/hr/UZ_live.bin', timeout=120).content, np.uint8)
    NH, ny, nx = M['hours'], M['ny'], M['nx']; cube = B[:NH * 4 * ny * nx].reshape(NH, 4, ny, nx).astype(float)
    sc = M['scale']; P = np.where(cube[:, 0] == 255, np.nan, cube[:, 0] / sc[0][0]); T = np.where(cube[:, 1] == 255, np.nan, cube[:, 1] / sc[1][0] - sc[1][1])
    t0 = dt.datetime.fromisoformat(M.get('start')); times = [t0 + dt.timedelta(hours=h) for h in range(NH)]  # local time
    out = {}
    for k, (_, _, la, lo) in enumerate(PLACES):
        j = int(round((lo - M['lon'][0]) / (M['lon'][1] - M['lon'][0]) * (nx - 1))); i = int(round((M['lat'][1] - la) / (M['lat'][1] - M['lat'][0]) * (ny - 1)))
        if not (0 <= i < ny and 0 <= j < nx): continue
        d = {}
        for h, tm in enumerate(times):
            p, t = P[h, i, j], T[h, i, j]
            if not np.isfinite(t): continue
            e = d.setdefault(tm.date().isoformat(), [0.0, 99.0, -99.0]); e[1] = min(e[1], t); e[2] = max(e[2], t)
            if np.isfinite(p) and t <= SNOW_T: e[0] = max(e[0], p)
        out[k] = {a: tuple(b) for a, b in d.items()}
    return out, M.get('run')


def metno():
    """{place index: {date: (snow chance-like %, tmin, tmax)}}: hours with precipitation ≥ 0.1 mm at +1° or colder; the chance from
    the 6-hour probability where given, else 70% when snow is in the forecast."""
    out = {}
    for k, (_, _, la, lo) in enumerate(PLACES):
        try:
            r = requests.get('https://api.met.no/weatherapi/locationforecast/2.0/complete', params=dict(lat=round(la, 3), lon=round(lo, 3)), headers=UA, timeout=60)
            r.raise_for_status(); ts = r.json()['properties']['timeseries']
        except Exception as e:
            print('met.no', k, e, flush=True); continue
        d = {}
        for x in ts:
            tm = dt.datetime.fromisoformat(x['time'].replace('Z', '+00:00')).replace(tzinfo=None) + dt.timedelta(hours=5)
            inst = x['data']['instant']['details']; t = inst.get('air_temperature')
            if t is None: continue
            e = d.setdefault(tm.date().isoformat(), [0.0, 99.0, -99.0]); e[1] = min(e[1], t); e[2] = max(e[2], t)
            nxt = x['data'].get('next_1_hours') or x['data'].get('next_6_hours') or {}
            det = nxt.get('details', {}); pr = det.get('precipitation_amount', 0) or 0; pp = det.get('probability_of_precipitation')
            sym = (nxt.get('summary') or {}).get('symbol_code', '')
            if t <= SNOW_T and (pr >= 0.1 or 'snow' in sym or 'sleet' in sym):
                e[0] = max(e[0], pp if pp is not None else (70.0 if 'snow' in sym else 50.0))
        out[k] = {a: tuple(b) for a, b in d.items()}
        time.sleep(1)
    return out


def build(fake=False):
    today = tz_now().date(); days = [today + dt.timedelta(days=n) for n in range(7)]
    if fake:
        rnd = np.random.default_rng(3); E = {k: {d.isoformat(): (float(rnd.choice([0, 0, 15, 40, 70])) if k in (1, 4) else 0.0, -4.0 + k, 6.0 + k) for d in days} for k in range(len(PLACES))}; N = E; run = 'fake'
    else:
        E, run = ecmwf(); N = metno()
    rows = []
    for k, (uz, ru, _, _) in enumerate(PLACES):
        ps, tn = [], []
        for d in days:
            a = E.get(k, {}).get(d.isoformat()); b = N.get(k, {}).get(d.isoformat())
            vals = [v[0] for v in (a, b) if v]; ps.append(round(float(np.mean(vals)) if vals else 0.0)); tn.append(min([v[1] for v in (a, b) if v] or [np.nan]))
        rows.append(dict(uz=uz, ru=ru, p=ps, tmin=[None if not np.isfinite(x) else round(float(x), 1) for x in tn]))
    now_t = None
    try:
        r = requests.get('https://api.met.no/weatherapi/locationforecast/2.0/compact', params=dict(lat=41.311, lon=69.279), headers=UA, timeout=60)
        now_t = r.json()['properties']['timeseries'][0]['data']['instant']['details']['air_temperature']
    except Exception: pass
    if now_t is None: now_t = (E.get(0, {}).get(today.isoformat()) or (0, 0, 8.0))[2]
    best = None
    for n, d in enumerate(days):
        for r_ in rows:
            if r_['p'][n] >= 40 and (best is None or n < best[0] or (n == best[0] and r_['p'][n] > best[2])): best = (n, r_, r_['p'][n])
    return dict(today=today.isoformat(), days=[d.isoformat() for d in days], rows=rows, now_t=float(now_t), best=None if not best else dict(day=days[best[0]].isoformat(), uz=best[1]['uz'], ru=best[1]['ru'], p=best[2]), run=run)


def topic(S):
    days = [dt.date.fromisoformat(d) for d in S['days']]; t = S['now_t']; T = round(t)
    tsg = lambda v: f"{'+' if v > 0 else ''}{v}°"
    b = S['best']
    def verdict(lang):
        if not b:
            return {'uz': 'Yaqin 7 kun ichida O‘zbekistonda qor ehtimoli past. Havo sovishini kutamiz — prognozni har kuni yangilab boramiz.',
                    'ru': 'В ближайшие 7 дней вероятность снега в Узбекистане низкая. Ждём похолодания — обновляем прогноз каждый день.'}[lang]
        d = dt.date.fromisoformat(b['day']); dd = f"{d.day} {MO[lang][d.month - 1]}"
        return {'uz': f"Eng yaqin qor ehtimoli: {dd}, {b['uz']} — {b['p']}%. Ikki jahon prognozi (ECMWF va MET Norway) bo‘yicha.",
                'ru': f"Ближайший вероятный снег: {dd}, {b['ru']} — {b['p']}%. По двум мировым прогнозам (ECMWF и MET Norway)."}[lang]
    gap = max(0, T - 1)
    # the coldest night ahead in Tashkent and in the mountains (both forecasts' lower value)
    tk, ch = S['rows'][0], S['rows'][1]
    def coldest(r):
        v = [(x, n) for n, x in enumerate(r['tmin']) if x is not None]
        return min(v) if v else (None, None)
    (ct, cn), (mt, mn) = coldest(tk), coldest(ch)
    dname = lambda n, lang: '' if n is None else f"{days[n].day} {MO[lang][days[n].month - 1]}"
    cold_uz = (f"Keyingi 7 kunda Toshkentda eng sovuq tun — {dname(cn, 'uz')}, {tsg(round(ct))} atrofida." if ct is not None else '') + (f" Chimyon tog‘larida {tsg(round(mt))} gacha." if mt is not None else '')
    cold_ru = (f"Самая холодная ночь в Ташкенте за 7 дней — {dname(cn, 'ru')}, около {tsg(round(ct))}." if ct is not None else '') + (f" В горах Чимгана до {tsg(round(mt))}." if mt is not None else '')
    snowy = [r for r in S['rows'] if max(r['p']) >= 40]
    where_uz = ('Qor ehtimoli yuqori joylar: ' + ', '.join(r['uz'] for r in snowy[:5]) + '.') if snowy else 'Hozircha hech bir shaharda qor ehtimoli 40% dan oshmayapti.'
    where_ru = ('Где вероятность снега выше всего: ' + ', '.join(r['ru'] for r in snowy[:5]) + '.') if snowy else 'Пока ни в одном городе вероятность снега не превышает 40%.'
    return {'id': 'snow', 'scene': ['snowline', 'snowcheck', 'frost2', 'snowtable', 'snowline2', 'frost', 'snowfall'],
            'uz': {'title': 'Qor qachon yog‘adi?', 'slides': [
                'Qor yog‘ishi uchun yerda harorat +1° va undan past, 1,5 km balandlikda esa −5° dan sovuq bo‘lishi, havoda namlik va bulut bo‘lishi kerak.',
                f"Hozir Toshkentda {tsg(T)}." + (f" Qor uchun yana {gap}° sovuqroq bo‘lishi kerak." if gap else ' Qor uchun harorat yetarli — endi bulut va namlik kerak.'),
                cold_uz + ' Qor uchun tunda va kunduzi ham sovuq bo‘lishi kerak — aks holda qor yerga tushib eriydi.',
                'Keyingi 7 kun: har bir shahar va tog‘lar uchun qor ehtimoli. Tog‘larda qor shaharlardan ancha oldin yog‘adi.',
                where_uz + ' Qamchiq dovoni va Chimyon yo‘lida qor va muz xavfini alohida kuzatib boring.',
                'Qor kunlari: qishki shinalar, sekin harakat va masofa. Ertalab yo‘llar muz bo‘lishi mumkin.',
                verdict('uz')]},
            'ru': {'title': 'Когда пойдёт снег?', 'slides': [
                'Для снега у земли должно быть +1° или холоднее, на высоте полтора километра — холоднее −5°, и нужны влага и облака.',
                f"Сейчас в Ташкенте {tsg(T)}." + (f" Для снега нужно похолодать ещё на {gap}°." if gap else ' Температура для снега подходит — нужны облака и влага.'),
                cold_ru + ' Для снега холодно должно быть и ночью, и днём — иначе снег тает, едва упав.',
                'Ближайшие 7 дней: вероятность снега по городам и в горах. В горах снег выпадает гораздо раньше, чем в городах.',
                where_ru + ' Отдельно следите за снегом и гололёдом на перевале Камчик и дороге на Чимган.',
                'В снежные дни: зимняя резина, низкая скорость и дистанция. Утром дороги могут быть скользкими.',
                verdict('ru')]},
            'extra_uz': dict(days=[f"{WD['uz'][d.weekday()]} {d.day}" for d in days], rows=[dict(name=r['uz'], p=r['p']) for r in S['rows']], now=dict(name='Toshkent', t=t)),
            'extra_ru': dict(days=[f"{WD['ru'][d.weekday()]} {d.day}" for d in days], rows=[dict(name=r['ru'], p=r['p']) for r in S['rows']], now=dict(name='Ташкент', t=t))}


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    S = build('--fake' in sys.argv); json.dump(S, open(out / 'snow.json', 'w'), ensure_ascii=False)
    print('snow', S['best'], 'Tashkent now', S['now_t'], flush=True)
    tp = topic(S)
    import explain_video
    TAG = {'uz': 'ECMWF va MET Norway prognozlari · 7 kun', 'ru': 'Прогнозы ECMWF и MET Norway · 7 дней'}
    for lang in ('uz', 'ru'):
        explain_video.render(tp, out, [lang], name='snow', extra=tp['extra_' + lang], tag=TAG)
    json.dump({'id': 'snow', 'uz': tp['uz']['title'], 'ru': tp['ru']['title'], 'best': S['best']}, open(out / 'snowmeta.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
