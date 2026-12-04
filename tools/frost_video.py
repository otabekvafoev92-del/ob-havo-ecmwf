"""«Sibir sovug‘i» — will the Siberian frost reach Uzbekistan in the next 15 days? From the ECMWF forecast (IFS 0.25°, via Open-Meteo):
the night temperatures on the cold air's way south (Siberia → Kazakhstan → Uzbekistan), the Siberian High's central pressure,
and Tashkent's 15 nights. A Siberian outbreak is counted when Tashkent's night falls to −5° or colder, or 7° below the first days
and below zero. The video (vertical, voiced, uz and ru) is made by explain_video.render with the scenes siberia / frosttable / frostbars.
Usage: python3 tools/frost_video.py OUTDIR [--fake]  → OUTDIR/frost_<lang>.mp4, OUTDIR/frost.json, OUTDIR/frostmeta.json"""
import json, pathlib, sys, time, datetime as dt
import numpy as np, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
# the cold air's way: Siberia, the Kazakh steppe (its gate), then Uzbekistan from north to south
PLACES = [('Novosibirsk', 'Новосибирск', 55.03, 82.92), ('Omsk', 'Омск', 54.99, 73.37), ('Astana', 'Астана', 51.17, 71.43), ('Nukus', 'Нукус', 42.461, 59.611),
          ('Toshkent', 'Ташкент', 41.311, 69.279), ('Samarqand', 'Самарканд', 39.655, 66.976), ('Farg‘ona', 'Фергана', 40.384, 71.784), ('Termiz', 'Термез', 37.224, 67.278)]
TK = 4  # Tashkent's row
HIGH = (51.0, 96.0)  # near the Siberian High's usual centre (Tuva / north-west Mongolia)
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MO = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
      'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}


def get(url, params, tries=4):
    for k in range(tries):
        try:
            r = requests.get(url, params=params, timeout=90)
            if r.status_code == 429: time.sleep(20 * (k + 1)); continue
            r.raise_for_status(); return r.json()
        except Exception as e:
            print('retry', url, e, flush=True); time.sleep(10 * (k + 1))
    raise RuntimeError('open-meteo failed')


def build(fake=False):
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5)).date()
    if fake:
        rnd = np.random.default_rng(1); days = [today + dt.timedelta(days=n) for n in range(15)]
        base = [-22, -15, -12, -3, 0, 1, -1, 3]
        rows = [dict(uz=u, ru=r, tmin=[round(b - 6 * np.sin(n / 3) + rnd.normal(0, 1.5), 1) for n in range(15)], tmax=[round(b + 8 + rnd.normal(0, 1.5), 1) for n in range(15)]) for (u, r, _, _), b in zip(PLACES, base)]
        hpa = 1046.0
    else:
        J = get('https://api.open-meteo.com/v1/forecast', dict(latitude=','.join(str(p[2]) for p in PLACES), longitude=','.join(str(p[3]) for p in PLACES),
                daily='temperature_2m_min,temperature_2m_max', models='ecmwf_ifs025', forecast_days=15, timezone='Asia/Tashkent'))
        J = J if isinstance(J, list) else [J]
        days = [dt.date.fromisoformat(d) for d in J[0]['daily']['time']]
        rows = [dict(uz=u, ru=r, tmin=[None if v is None else round(v, 1) for v in j['daily']['temperature_2m_min']], tmax=[None if v is None else round(v, 1) for v in j['daily']['temperature_2m_max']])
                for (u, r, _, _), j in zip(PLACES, J)]
        P = get('https://api.open-meteo.com/v1/forecast', dict(latitude=HIGH[0], longitude=HIGH[1], hourly='pressure_msl', models='ecmwf_ifs025', forecast_days=3, timezone='Asia/Tashkent'))
        hpa = max(v for v in P['hourly']['pressure_msl'] if v is not None)
    tk = rows[TK]['tmin']; first = np.nanmean([v for v in tk[:2] if v is not None])
    arrive = None
    for n, v in enumerate(tk):
        if v is None: continue
        if v <= -5 or (v <= 0 and v <= first - 7): arrive = n; break
    cn = int(np.nanargmin([99 if v is None else v for v in tk]))
    sib = min(v for v in rows[0]['tmin'] if v is not None)
    return dict(today=today.isoformat(), days=[d.isoformat() for d in days], rows=rows, hpa=round(float(hpa)), arrive=arrive, coldest=dict(n=cn, t=tk[cn]), sib=sib, first=round(float(first), 1))


def topic(S):
    days = [dt.date.fromisoformat(d) for d in S['days']]
    sg = lambda v: f"{'+' if v > 0.5 else ''}{round(v)}°".replace('-', '−')
    dn = lambda n, L: f"{days[n].day} {MO[L][days[n].month - 1]}"
    R = S['rows']; nov, ast, tk = R[0], R[2], R[TK]
    hpa, a, c = S['hpa'], S['arrive'], S['coldest']
    strong = hpa >= 1040
    sib_uz = f"Hozir Sibirda sovuq havo to‘planmoqda — bu Sibir antisikloni. Uning markazida bosim {hpa} gektopaskal" + (' — juda kuchli.' if strong else '.') + f" Novosibirskda tunlar {sg(min(v for v in nov['tmin'][:3] if v is not None))} gacha."
    sib_ru = f"Сейчас в Сибири копится холодный воздух — это Сибирский антициклон. Давление в его центре {hpa} гектопаскалей" + (' — очень мощный.' if strong else '.') + f" В Новосибирске ночью до {sg(min(v for v in nov['tmin'][:3] if v is not None))}."
    am = min(v for v in ast['tmin'] if v is not None); an = ast['tmin'].index(am)
    gate_uz = f"Sovuq havo og‘ir, u janubga — Qozog‘iston dashtlari orqali oqib keladi. Astana — darvoza: u yerda {dn(an, 'uz')} tunda {sg(am)} kutilmoqda."
    gate_ru = f"Холодный воздух тяжёлый и стекает на юг — через казахстанские степи. Астана — ворота: там {dn(an, 'ru')} ночью ожидается {sg(am)}."
    tab_uz = 'Keyingi 10 kun tungi harorat: Sibirdan O‘zbekistongacha. Ko‘k qancha to‘q bo‘lsa, shuncha sovuq.'
    tab_ru = 'Ночная температура на 10 дней: от Сибири до Узбекистана. Чем темнее синий, тем холоднее.'
    bars_uz = f"Toshkentda 15 kun: eng sovuq tun — {dn(c['n'], 'uz')}, {sg(c['t'])} atrofida."
    bars_ru = f"Ташкент на 15 дней: самая холодная ночь — {dn(c['n'], 'ru')}, около {sg(c['t'])}."
    if a is not None:
        v_uz = f"Xulosa: ECMWF prognozi bo‘yicha Sibir sovug‘i {dn(a, 'uz')} atrofida O‘zbekistonga yetib kelishi mumkin. Toshkentda tunda {sg(tk['tmin'][a])} gacha sovuydi."
        v_ru = f"Итог: по прогнозу ECMWF сибирский холод может дойти до Узбекистана около {dn(a, 'ru')}. В Ташкенте ночью до {sg(tk['tmin'][a])}."
    else:
        v_uz = f"Xulosa: yaqin 15 kunda kuchli Sibir sovug‘i O‘zbekistonga yetib kelmaydi. Toshkentda tunlar {sg(c['t'])} dan sovuq bo‘lmaydi. Prognozni har kuni yangilaymiz."
        v_ru = f"Итог: в ближайшие 15 дней сильный сибирский холод до Узбекистана не дойдёт. В Ташкенте ночи не холоднее {sg(c['t'])}. Обновляем прогноз каждый день."
    adv_uz = 'Sovuq kunlarda: suv quvurlarini isiting, mashinaga antifriz quying. Gaz isitgichli xonani albatta shamollating — is gazi xavfli.'
    adv_ru = 'В морозы: утеплите трубы, залейте в машину антифриз. Комнату с газовым обогревателем обязательно проветривайте — угарный газ опасен.'
    norm_uz = 'Toshkentda yanvarda odatda tunlar −3° atrofida. Sibir sovug‘i kelganda −10° va undan ham sovuq bo‘ladi.'
    norm_ru = 'Обычно в январе ночи в Ташкенте около −3°. Когда приходит сибирский холод, бывает −10° и холоднее.'
    ex = lambda L: dict(days=[f"{WD[L][d.weekday()]} {d.day}" for d in days], rows=[dict(name=r[L], t=r['tmin']) for r in R],
                        tk=dict(name=tk[L], tmin=tk['tmin'], tmax=tk['tmax']), hpa=hpa, sib=dict(name=nov[L], t=min(v for v in nov['tmin'][:3] if v is not None)),
                        uzt=dict(name=tk[L], t=tk['tmin'][0]), arrive=a)
    return {'id': 'frost', 'scene': ['siberia', 'high', 'frosttable', 'frostbars', 'frost', 'frost2', 'snowfall'],
            'uz': {'title': 'Sibir sovug‘i keladimi?', 'slides': [sib_uz, gate_uz, tab_uz, bars_uz, norm_uz, adv_uz, v_uz]},
            'ru': {'title': 'Придут ли сибирские морозы?', 'slides': [sib_ru, gate_ru, tab_ru, bars_ru, norm_ru, adv_ru, v_ru]},
            'extra_uz': ex('uz'), 'extra_ru': ex('ru')}


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    S = build('--fake' in sys.argv); json.dump(S, open(out / 'frost.json', 'w'), ensure_ascii=False)
    print('frost', S['hpa'], 'hPa, arrive', S['arrive'], 'coldest', S['coldest'], flush=True)
    tp = topic(S)
    if '--text' in sys.argv:
        for L in ('uz', 'ru'): print('\n'.join(tp[L]['slides']))
        return
    import explain_video
    TAG = {'uz': 'ECMWF prognozi · 15 kun', 'ru': 'Прогноз ECMWF · 15 дней'}
    for lang in ('uz', 'ru'):
        explain_video.render(tp, out, [lang], name='frost', extra=tp['extra_' + lang], tag=TAG)
    json.dump({'id': 'frost', 'uz': tp['uz']['title'], 'ru': tp['ru']['title'], 'arrive': S['arrive'], 'hpa': S['hpa'], 'coldest': S['coldest'], 'days': S['days'], 'tk': S['rows'][TK]['tmin']}, open(out / 'frostmeta.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
