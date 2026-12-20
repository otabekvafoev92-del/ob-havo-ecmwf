"""The mountain resorts of Uzbekistan, Kyrgyzstan and Kazakhstan for 3 days in 3-hour steps, at two heights each (the base and the top):
ECMWF IFS 0.25° through the Open-Meteo API (models=ecmwf_ifs025, temperature brought to the given height), plus the temperature and the wind
at 850 / 700 / 500 hPa (≈1.5 / 3 / 5.5 km) and the freezing level from them.
Usage: python tools/mtn3d_data.py OUT → OUT/mtn3d.json"""
import sys, json, time, pathlib, datetime as dt
import requests

UA = {'User-Agent': 'osmon-weather/1.0 (Telegram @ObHavo_ECMWF_bot)'}
# id, flag, names (uz, ru, en), lat, lon, base m, top m, peak (names, lat, lon, height m) shown on the map
SPOTS = [
    ('amirsoy', '🇺🇿', ('Amirsoy', 'Амирсой', 'Amirsoy'), 41.490, 69.995, 1600, 2290, (('Katta Chimyon', 'Большой Чимган', 'Greater Chimgan'), 41.553, 70.016, 3309)),
    ('chimgan', '🇺🇿', ('Chimyon', 'Чимган', 'Chimgan'), 41.545, 70.010, 1600, 2200, None),
    ('beldersay', '🇺🇿', ('Beldersoy', 'Бельдерсай', 'Beldersay'), 41.520, 70.070, 1600, 3000, None),
    ('zomin', '🇺🇿', ('Zomin', 'Зомин', 'Zaamin'), 39.620, 68.430, 2000, 3000, (('Shavkartog‘', 'Шавкартау', 'Shavkartau'), 39.55, 68.58, 3500)),
    ('kashkasuu', '🇰🇬', ('Kashka-Suu', 'Кашка-Суу', 'Kashka-Suu'), 42.640, 74.500, 2000, 2800, (('Semyonov-Tyan-Shanskiy', 'пик Семёнова-Тян-Шанского', 'Semyonov-Tyan-Shansky'), 42.52, 74.48, 4895)),
    ('karakol', '🇰🇬', ('Qoraqo‘l', 'Каракол', 'Karakol'), 42.430, 78.530, 2300, 3040, (('Qorako‘l cho‘qqisi', 'пик Каракол', 'Karakol Peak'), 42.33, 78.45, 5280)),
    ('shymbulak', '🇰🇿', ('Shimbuloq', 'Шымбулак', 'Shymbulak'), 43.128, 77.080, 2260, 3200, (('Talg‘ar', 'пик Талгар', 'Talgar'), 43.10, 77.33, 4979)),
    # the passes (20.12.2026, the owner): the road's weather at the top of the pass and on the way up
    ('kamchik', '🇺🇿', ('Qamchiq dovoni', 'Перевал Камчик', 'Kamchik Pass'), 41.083, 70.517, 1850, 2267, None),
    ('takhta', '🇺🇿', ('Taxtaqoracha dovoni', 'Перевал Тахтакарача', 'Takhtakaracha Pass'), 39.280, 66.920, 1300, 1675, None),
    ('tooashuu', '🇰🇬', ('To‘o-Ashuu dovoni', 'Перевал Тоо-Ашуу', 'Too-Ashuu Pass'), 42.330, 73.820, 2800, 3586, None),
]
PASSES = {'kamchik', 'takhta', 'tooashuu'}
PEAKS = [(('Lenin cho‘qqisi', 'пик Ленина', 'Lenin Peak'), 39.34, 72.88, 7134), (('Xon Tangri', 'Хан-Тенгри', 'Khan Tengri'), 42.21, 80.17, 7010),
         (('G‘alaba cho‘qqisi', 'пик Победы', 'Jengish Chokusu'), 42.04, 80.13, 7439), (('Hazrati Sulton', 'Хазрет-Султан', 'Hazrat Sulton'), 38.92, 68.49, 4643),
         (('Adelung cho‘qqisi', 'пик Аделунга', 'Adelung Peak'), 42.08, 70.85, 4301)]
HOURLY = ['temperature_2m', 'snowfall', 'precipitation', 'rain', 'cloud_cover', 'wind_speed_10m', 'wind_gusts_10m', 'weather_code',
          'temperature_850hPa', 'temperature_700hPa', 'temperature_500hPa', 'geopotential_height_850hPa', 'geopotential_height_700hPa', 'geopotential_height_500hPa',
          'wind_speed_700hPa', 'wind_speed_500hPa']


def get(params):
    for k in range(5):
        try:
            r = requests.get('https://api.open-meteo.com/v1/forecast', params=params, headers=UA, timeout=60)
            if r.status_code == 200: return r.json()
            print('open-meteo', r.status_code, r.text[:300], flush=True)
        except Exception as e: print('open-meteo', e, flush=True)
        time.sleep(5 * (k + 1))
    raise RuntimeError('open-meteo failed')


def freezing(T, Z):
    """the freezing level (m) from the temperature at 850/700/500 hPa and their heights; None when it is below 850 hPa"""
    pts = [(z, t) for t, z in zip(T, Z) if t is not None and z is not None]
    for (z0, t0), (z1, t1) in zip(pts, pts[1:]):
        if t0 >= 0 > t1: return z0 + (z1 - z0) * t0 / (t0 - t1)
    if pts and pts[0][1] < 0: return max(0.0, pts[0][0] + pts[0][1] / 0.0065 * 1)   # below 850 hPa: from the lapse rate (6.5 °C / km)
    return pts[-1][0] if pts else None


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); res = []
    for sid, flag, names, la, lo, base, top, peak in SPOTS:
        lv = {}
        for nm, el in (('base', base), ('top', top)):
            j = get(dict(latitude=la, longitude=lo, elevation=el, hourly=','.join(HOURLY), models='ecmwf_ifs025', forecast_days=4, timezone='Asia/Tashkent'))
            H = j['hourly']; ix = [i for i, t in enumerate(H['time']) if int(t[11:13]) % 3 == 2][:26]   # Tashkent 02, 05, 08 … = the model's 3-hour steps
            g = lambda k: [H.get(k, [None] * len(H['time']))[i] for i in ix]
            snow3 = [sum(x or 0 for x in H['snowfall'][max(0, i - 2):i + 1]) for i in ix]   # cm in the 3 hours to the step
            prec3 = [sum(x or 0 for x in H['precipitation'][max(0, i - 2):i + 1]) for i in ix]
            fz = [freezing([a, b, c], [d, e, f]) for a, b, c, d, e, f in zip(g('temperature_850hPa'), g('temperature_700hPa'), g('temperature_500hPa'),
                                                                                   g('geopotential_height_850hPa'), g('geopotential_height_700hPa'), g('geopotential_height_500hPa'))]
            lv[nm] = dict(el=el, t=g('temperature_2m'), snow=[round(x, 1) for x in snow3], prec=[round(x, 1) for x in prec3], cloud=g('cloud_cover'),
                          wind=g('wind_speed_10m'), gust=g('wind_gusts_10m'), code=g('weather_code'), t850=g('temperature_850hPa'), t700=g('temperature_700hPa'),
                          t500=g('temperature_500hPa'), w700=g('wind_speed_700hPa'), w500=g('wind_speed_500hPa'), fz=[round(x) if x is not None else None for x in fz])
            times = [H['time'][i] for i in ix]
            if nm == 'top':   # the summit is in the free air: its temperature from 850 / 700 / 500 hPa at its own height (the 2 m value of the model's smooth ground is kept as t2m)
                fa = []
                for a8, a7, a5, z8, z7, z5, t2 in zip(lv['top']['t850'], lv['top']['t700'], lv['top']['t500'], g('geopotential_height_850hPa'), g('geopotential_height_700hPa'), g('geopotential_height_500hPa'), lv['top']['t']):
                    pts = [(z, t) for z, t in ((z8, a8), (z7, a7), (z5, a5)) if z is not None and t is not None]
                    v = t2
                    for (za, ta), (zb, tb) in zip(pts, pts[1:]):
                        if za <= el <= zb: v = ta + (tb - ta) * (el - za) / (zb - za)
                    if pts and el < pts[0][0]: v = pts[0][1] + (pts[0][0] - el) * 0.0065
                    fa.append(round(v, 1))
                lv['top']['t2m'] = lv['top']['t']; lv['top']['t'] = fa
        res.append(dict(id=sid, kind='pass' if sid in PASSES else 'resort', flag=flag, names=names, lat=la, lon=lo, base_m=base, top_m=top, peak=peak, times=times, **lv))
        print(sid, 'top t', lv['top']['t'][:8], 'snow', lv['top']['snow'][:8], 'fz', lv['top']['fz'][:4], flush=True)
    (out / 'mtn3d.json').write_text(json.dumps(dict(made=dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes'), model='ECMWF IFS 0.25° (Open-Meteo)',
                                                    spots=res, peaks=PEAKS), ensure_ascii=False))


if __name__ == '__main__':
    main()
