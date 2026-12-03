"""Posts the finished region videos to the channel: each video with a short caption in Uzbek AND Russian, then one text with every region's outlook in both languages.
Usage: python tools/post_regions.py CHAT_ID BRANCH_DIR [--only part1,part2,48h,rep15,rep48] [--dry]"""
import sys, os, json, datetime as dt, pathlib, requests
CHAT, SRC = sys.argv[1], pathlib.Path(sys.argv[2]); DRY = '--dry' in sys.argv
ONLY = (sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else ['part1', 'part2', '48h'])
TOK = os.environ.get('TELEGRAM_BOT_TOKEN', '')
PROV = [('Toshkent shahri', 'г. Ташкент', 41.311, 69.279), ('Toshkent viloyati', 'Ташкентская область', 41.0, 69.36), ('Andijon viloyati', 'Андижанская область', 40.783, 72.344),
        ('Farg‘ona viloyati', 'Ферганская область', 40.384, 71.784), ('Namangan viloyati', 'Наманганская область', 40.998, 71.673), ('Sirdaryo viloyati', 'Сырдарьинская область', 40.49, 68.785),
        ('Jizzax viloyati', 'Джизакская область', 40.116, 67.842), ('Samarqand viloyati', 'Самаркандская область', 39.655, 66.976), ('Qashqadaryo viloyati', 'Кашкадарьинская область', 38.861, 65.79),
        ('Surxondaryo viloyati', 'Сурхандарьинская область', 37.224, 67.278), ('Buxoro viloyati', 'Бухарская область', 39.768, 64.421), ('Navoiy viloyati', 'Навоийская область', 40.103, 65.374),
        ('Xorazm viloyati', 'Хорезмская область', 41.55, 60.631), ('Qoraqalpog‘iston Respublikasi', 'Республика Каракалпакстан', 42.461, 59.611)]
MUZ = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
MRU = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
CAP = {
    'part1': ('15 kunlik ob-havo · 1-qism', 'Toshkent shahri va viloyati, Andijon, Farg‘ona, Namangan, Sirdaryo, Jizzax', 'Прогноз на 15 дней · часть 1', 'г. Ташкент и область, Андижан, Фергана, Наманган, Сырдарья, Джизак', 'Har 3 soatda bitta kadr', 'Один кадр каждые 3 часа'),
    'part2': ('15 kunlik ob-havo · 2-qism', 'Samarqand, Qashqadaryo, Surxondaryo, Buxoro, Navoiy, Xorazm, Qoraqalpog‘iston', 'Прогноз на 15 дней · часть 2', 'Самарканд, Кашкадарья, Сурхандарья, Бухара, Навои, Хорезм, Каракалпакстан', 'Har 3 soatda bitta kadr', 'Один кадр каждые 3 часа'),
    '48h': ('48 soatlik ob-havo · 14 viloyat', 'Butun respublika bo‘yicha, har bir viloyatga yaqinlashib', 'Прогноз на 48 часов · 14 областей', 'По всей республике, с приближением к каждой области', 'Har 3 soatda bitta kadr', 'Один кадр каждые 3 часа'),
    'rep15': ('Butun O‘zbekiston · 15 kunlik ob-havo', 'Respublikaning umumiy xaritasi', 'Вся республика · прогноз на 15 дней', 'Общая карта республики', 'Har 3 soatda bitta kadr', 'Один кадр каждые 3 часа'),
    'rep48': ('Butun O‘zbekiston · 48 soatlik ob-havo', 'Respublikaning umumiy xaritasi', 'Вся республика · прогноз на 48 часов', 'Общая карта республики', 'Har 3 soatda bitta kadr', 'Один кадр каждые 3 часа'),
}
FILE = {'part1': 'regions_seg15a_uz.mp4', 'part2': 'regions_seg15b_uz.mp4', '48h': 'regions_seg48_uz.mp4', 'rep15': 'republic_15_uz.mp4', 'rep48': 'republic_48_uz.mp4'}


def caption(k):
    tu, su, tr, sr, fu, fr = CAP[k]
    return (f'🎬 <b>{tu}</b>\n{su}.\nPastdagi grafik: ustunlar — yog‘in ehtimoli, chiziq — harorat. {fu}.\n\n'
            f'🎬 <b>{tr}</b>\n{sr}.\nГрафик внизу: столбики — вероятность осадков, линия — температура. {fr}.\n\n🤖 @ObHavo_ECMWF_bot')


def outlook():
    lat = ','.join(str(p[2]) for p in PROV); lon = ','.join(str(p[3]) for p in PROV)
    j = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=lat, longitude=lon, daily='temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum', models='ecmwf_ifs025', forecast_days=15, timezone='Asia/Tashkent'), timeout=60).json()
    j = j if isinstance(j, list) else [j]
    du, dr = ['🗺 <b>14 viloyat · keyingi 15 kun</b>'], ['🗺 <b>14 областей · ближайшие 15 дней</b>']
    for p, r in zip(PROV, j):
        d = {k.replace('_ecmwf_ifs025', ''): v for k, v in r['daily'].items()}; t = d['time']; tmax = max(d['temperature_2m_max']); tmin = min(d['temperature_2m_min'])
        pr = [x or 0 for x in d['precipitation_sum']]; sn = [x or 0 for x in d['snowfall_sum']]; k = max(range(len(pr)), key=lambda i: pr[i])
        dd = dt.date.fromisoformat(t[k]); snow = sn[k] >= 0.3 or (tmax <= 1)
        tt = f'{tmin:+.0f}…{tmax:+.0f}°'.replace('+0', '0')
        if pr[k] < 1.0: eu, er = 'sezilarli yog‘in kutilmaydi', 'заметных осадков не ожидается'
        else:
            eu = f'eng ko‘p {"qor" if snow else "yog‘in"}: {dd.day}-{MUZ[dd.month - 1]}, ≈{pr[k]:.0f} mm'
            er = f'больше всего {"снега" if snow else "осадков"}: {dd.day} {MRU[dd.month - 1]}, ≈{pr[k]:.0f} мм'
        du.append(f'• <b>{p[0]}</b>: {tt}; {eu}'); dr.append(f'• <b>{p[1]}</b>: {tt}; {er}')
    src_u, src_r = '\nMa’lumot: ECMWF IFS. Batafsil: @ObHavo_ECMWF_bot', '\nДанные: ECMWF IFS. Подробнее: @ObHavo_ECMWF_bot'
    return '\n'.join(du) + src_u + '\n\n' + '\n'.join(dr) + src_r


def api(m, **kw):
    r = requests.post(f'https://api.telegram.org/bot{TOK}/{m}', timeout=900, **kw); print(m, r.status_code, r.text[:200]); r.raise_for_status()


for k in ONLY:
    f = SRC / FILE[k]; assert f.exists(), f
    print(k, f.stat().st_size, '\n' + caption(k))
    if not DRY:
        with open(f, 'rb') as fh: api('sendVideo', data=dict(chat_id=CHAT, caption=caption(k), parse_mode='HTML', supports_streaming='true', width=1920, height=1080), files=dict(video=fh))
txt = outlook(); print(txt, len(txt))
if not DRY and ONLY and any(k in ONLY for k in ('part1', 'part2', '48h')): api('sendMessage', data=dict(chat_id=CHAT, text=txt, parse_mode='HTML', disable_web_page_preview='true'))
