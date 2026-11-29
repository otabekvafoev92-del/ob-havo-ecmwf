"""«7 kun soatma-soat» — a meteogram video: Tashkent and the Chimgan mountains, 7 days in 3-hour steps: temperature, wind,
the clouds by height (0–10 km, from the cloud cover on pressure levels), sea-level pressure, the freezing level, rain and snow.
Data: Open-Meteo (best match of the global models: ECMWF, GFS, ICON), free. Vertical, voiced, uz and ru (explain_video.render, scenes mgram*).
Usage: python3 tools/meteogram_video.py OUTDIR [--fake] [--text]  → OUTDIR/mgram_<lang>.mp4, OUTDIR/mgram.json, OUTDIR/mgrammeta.json"""
import json, pathlib, sys, time, datetime as dt
import numpy as np, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
PLACES = [dict(uz='Toshkent', ru='Ташкент', lat=41.311, lon=69.279, elev=None), dict(uz='Chimyon tog‘lari', ru='Горы Чимгана', lat=41.53, lon=70.03, elev=1600)]
LEV = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200]
STD_H = {1000: 110, 925: 760, 850: 1460, 700: 3010, 600: 4200, 500: 5570, 400: 7190, 300: 9160, 250: 10360, 200: 11780}  # standard atmosphere, m
WD = {'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], 'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']}
MO = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
      'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}


def get(params, tries=4):
    for k in range(tries):
        try:
            r = requests.get('https://api.open-meteo.com/v1/forecast', params=params, timeout=90)
            if r.status_code == 429: time.sleep(25 * (k + 1)); continue
            r.raise_for_status(); return r.json()
        except Exception as e:
            print('retry', e, flush=True); time.sleep(10 * (k + 1))
    raise RuntimeError('open-meteo failed')


def place(p, fake=False):
    """3-hourly series for 7 days: t, wind (speed, dir), precipitation and snow (sums over the 3 h), pressure, freezing level,
    and the cloud cover per level with the level's height (m)."""
    if fake:
        n = 168; rnd = np.random.default_rng(2); hrs = np.arange(n)
        t0 = dt.datetime.combine((dt.datetime.utcnow() + dt.timedelta(hours=5)).date(), dt.time())
        H = dict(time=[(t0 + dt.timedelta(hours=int(h))).isoformat() for h in hrs], temperature_2m=list(-3 + 5 * np.sin((hrs - 9) / 24 * 2 * np.pi) - hrs / 40 + (0 if p['elev'] is None else -6)),
                 precipitation=list(np.clip(rnd.normal(0, 0.4, n) + 0.6 * np.exp(-((hrs - 50) / 8) ** 2) * 3, 0, None)), snowfall=list(np.clip(rnd.normal(0, 0.2, n) + 0.5 * np.exp(-((hrs - 52) / 8) ** 2) * 3, 0, None)),
                 wind_speed_10m=list(3 + 3 * rnd.random(n)), wind_direction_10m=list(300 + 30 * rnd.random(n)), pressure_msl=list(1024 + 4 * np.cos(hrs / 30)), freezing_level_height=list(1500 + 800 * np.sin(hrs / 20)))
        for l in LEV: H[f'cloud_cover_{l}hPa'] = list(np.clip(60 * np.exp(-((hrs - 50) / 12) ** 2) * (1.4 if l in (700, 600, 500) else 0.8) + rnd.normal(0, 15, n), 0, 100)); H[f'geopotential_height_{l}hPa'] = [STD_H[l]] * n
        H.update(dew_point_2m=[v - 4 for v in H['temperature_2m']], wind_gusts_10m=[v * 1.8 for v in H['wind_speed_10m']], weather_code=[int(x) for x in rnd.choice([0, 1, 2, 3, 61, 71, 45], n)])
        H.update(cloud_cover_low=H['cloud_cover_850hPa'], cloud_cover_mid=H['cloud_cover_600hPa'], cloud_cover_high=H['cloud_cover_300hPa'])
    else:
        v = ['temperature_2m', 'dew_point_2m', 'wind_gusts_10m', 'weather_code', 'precipitation', 'snowfall', 'wind_speed_10m', 'wind_direction_10m', 'pressure_msl', 'freezing_level_height', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high']
        v += [f'cloud_cover_{l}hPa' for l in LEV] + [f'geopotential_height_{l}hPa' for l in LEV]
        q = dict(latitude=p['lat'], longitude=p['lon'], hourly=','.join(v), forecast_days=7, timezone='Asia/Tashkent', wind_speed_unit='ms')
        if p['elev']: q['elevation'] = p['elev']
        H = get(q)['hourly']
    n = len(H['time']); idx = list(range(0, n, 3))
    num = lambda a: np.array([np.nan if x is None else x for x in (H.get(a) or [None] * n)], float)
    T, PR, SN, WS, WDIR, PM, FZ = (num(k) for k in ('temperature_2m', 'precipitation', 'snowfall', 'wind_speed_10m', 'wind_direction_10m', 'pressure_msl', 'freezing_level_height'))
    s3 = lambda a: [round(float(np.nansum(a[i:i + 3])), 2) for i in idx]
    at = lambda a, d=1: [None if not np.isfinite(a[i]) else round(float(a[i]), d) for i in idx]
    lev_ok = all(np.isfinite(num(f'cloud_cover_{l}hPa')).any() for l in (850, 700, 500))
    clouds = []
    if lev_ok:
        for l in LEV:
            c, z = num(f'cloud_cover_{l}hPa'), num(f'geopotential_height_{l}hPa')
            clouds.append(dict(h=[STD_H[l] if not np.isfinite(z[i]) else round(float(z[i])) for i in idx], c=[0 if not np.isfinite(c[i]) else round(float(c[i])) for i in idx]))
    else:  # the three bands at their usual heights
        for k, hh in (('cloud_cover_low', 1200), ('cloud_cover_mid', 4500), ('cloud_cover_high', 8500)):
            c = num(k); clouds.append(dict(h=[hh] * len(idx), c=[0 if not np.isfinite(c[i]) else round(float(c[i])) for i in idx]))
    TD, WG_, WC = num('dew_point_2m'), num('wind_gusts_10m'), num('weather_code')
    wcode = [int(np.nanmax(WC[i:i + 3])) if np.isfinite(WC[i:i + 3]).any() else 0 for i in idx]  # the 3 hours' worst weather
    return dict(time=[H['time'][i] for i in idx], t=at(T), td=at(TD), wg=at(WG_), code=wcode, pr=s3(PR), sn=s3(SN), ws=at(WS), wd=at(WDIR, 0), p=at(PM), fz=at(FZ, 0), clouds=clouds, levels=lev_ok)


def build(fake=False):
    out = []
    for p in PLACES:
        out.append(dict(uz=p['uz'], ru=p['ru'], elev=p['elev'], **place(p, fake))); time.sleep(2)
    return dict(made=(dt.datetime.utcnow() + dt.timedelta(hours=5)).isoformat(timespec='minutes'), places=out)


def daytot(P, key):
    d = {}
    for tm, v in zip(P['time'], P[key]): d[tm[:10]] = d.get(tm[:10], 0) + (v or 0)
    return d


def topic(S):
    sg = lambda v: f"{'+' if v > 0.5 else ''}{round(v)}°".replace('-', '−')
    dn = lambda s, L: f"{int(s[8:10])} {MO[L][int(s[5:7]) - 1]}"
    tk, mt = S['places']
    def summ(P, L):
        T = [v for v in P['t'] if v is not None]; lo, hi = min(T), max(T); pr = daytot(P, 'pr'); sn = daytot(P, 'sn')
        wet = max(pr, key=pr.get); snowy = max(sn, key=sn.get)
        return lo, hi, wet, pr[wet], snowy, sn[snowy], sum(pr.values()), sum(sn.values())
    lo, hi, wet, wv, snd, sv, ptot, stot = summ(tk, 'uz'); mlo, mhi, mwet, mwv, msnd, msv, mptot, mstot = summ(mt, 'uz')
    cl = tk['clouds']; thick = None
    for i, tm in enumerate(tk['time']):  # the thickest cloud: the most levels at ≥ 70 %
        k = sum(1 for L_ in cl if L_['c'][i] >= 70)
        if k and (thick is None or k > thick[1]): thick = (tm, k)
    fz = [v for v in mt['fz'] if v is not None]; fzlo = min(fz) if fz else None
    p = [v for v in tk['p'] if v is not None]; plo, phi = (min(p), max(p)) if p else (None, None)
    def tx(L):
        U = L == 'uz'
        s1 = (f"Toshkent, 7 kun soatma-soat. Harorat {sg(lo)} dan {sg(hi)} gacha." if U else f"Ташкент, 7 дней по часам. Температура от {sg(lo)} до {sg(hi)}.") + \
             ((f" Eng ko‘p yog‘in — {dn(wet, L)}, {round(wv, 1)} mm." if U else f" Больше всего осадков — {dn(wet, L)}, {round(wv, 1)} мм.") if wv >= 0.3 else (' Yog‘in deyarli kutilmaydi.' if U else ' Осадков почти не ожидается.'))
        s2 = ('Kulrang — bulutlar, balandlik bo‘yicha 10 kilometrgacha. Qanchalik to‘q bo‘lsa, bulut shunchalik qalin.' if U else 'Серым — облака по высоте до десяти километров. Чем темнее, тем плотнее облака.') + \
             ((f" Eng qalin bulut — {dn(thick[0][:10], L)}." if U else f" Самые плотные облака — {dn(thick[0][:10], L)}.") if thick else '')
        s3 = (f"Chiziq — havo bosimi: {round(plo)} dan {round(phi)} gektopaskalgacha. Bosim tushsa — yog‘in ehtimoli oshadi." if U else f"Линия — давление: от {round(plo)} до {round(phi)} гектопаскалей. Когда давление падает, растёт вероятность осадков.") if plo else ''
        s4 = (f"Chimyon tog‘larida harorat {sg(mlo)} dan {sg(mhi)} gacha." if U else f"В горах Чимгана температура от {sg(mlo)} до {sg(mhi)}.") + \
             ((f" Qor jami {round(mstot, 1)} sm, eng ko‘p — {dn(msnd, L)}." if U else f" Снега всего {round(mstot, 1)} см, больше всего — {dn(msnd, L)}.") if mstot >= 0.5 else (' Qor kutilmaydi.' if U else ' Снега не ожидается.'))
        s5 = ((f"Ko‘k punktir — nol daraja balandligi. U {round(fzlo)} metrgacha tushadi: undan yuqorida yog‘in qor bo‘lib yog‘adi." if U else f"Голубой пунктир — высота нулевой изотермы. Она опускается до {round(fzlo)} метров: выше неё осадки идут снегом.") if fzlo is not None else '')
        s6 = ('Prognoz har kuni yangilanadi. Ob-havoni kuzatib boring — kanalga obuna bo‘ling!' if U else 'Прогноз обновляется каждый день. Следите за погодой — подписывайтесь на канал!')
        return [s for s in (s1, s2, s3, s4, s5, s6) if s]
    sc = ['mgram0', 'mgram0c', 'mgram0p', 'mgram1', 'mgram1f', 'snowfall']
    uz, ru = tx('uz'), tx('ru'); n = min(len(uz), len(ru))
    if len(uz) < 6: sc = [s for s, keep in zip(sc, [True, True, bool(plo), True, fzlo is not None, True]) if keep]
    ex = lambda L: dict(places=[dict(name=P[L], elev=P['elev'], time=P['time'], t=P['t'], pr=P['pr'], sn=P['sn'], ws=P['ws'], wd=P['wd'], p=P['p'], fz=P['fz'], clouds=P['clouds'],
                                     days=[f"{WD[L][dt.date.fromisoformat(d).weekday()]} {int(d[8:10])}" for d in dict.fromkeys(t[:10] for t in P['time'])]) for P in S['places']])
    return {'id': 'mgram', 'scene': sc[:n], 'uz': {'title': '7 kun soatma-soat', 'slides': uz[:n]}, 'ru': {'title': '7 дней по часам', 'slides': ru[:n]}, 'extra_uz': ex('uz'), 'extra_ru': ex('ru')}


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    S = build('--fake' in sys.argv); json.dump(S, open(out / 'mgram.json', 'w'), ensure_ascii=False)
    print('mgram levels', [P['levels'] for P in S['places']], flush=True)
    tp = topic(S)
    if '--text' in sys.argv:
        for L in ('uz', 'ru'): print('\n'.join(tp[L]['slides']))
        return tp
    import explain_video
    TAG = {'uz': 'Toshkent va Chimyon · 7 kun, har 3 soat', 'ru': 'Ташкент и Чимган · 7 дней, каждые 3 часа'}
    for lang in ('uz', 'ru'):
        explain_video.render(tp, out, [lang], name='mgram', extra=tp['extra_' + lang], tag=TAG)
    json.dump({'id': 'mgram', 'uz': tp['uz']['title'], 'ru': tp['ru']['title']}, open(out / 'mgrammeta.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
