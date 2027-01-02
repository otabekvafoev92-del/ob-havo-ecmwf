"""Osmon short: «Today / Tonight in the regions» — 15 cities of Uzbekistan, vertical 1080×1920, ≈ 33–45 s, with the voice (UZ Akmal, RU Sergei)
over quiet music (the owner, 02.01.2027): each city is read while its card is lit; the timing follows the narration.

The scene is drawn in a browser canvas (short_scene.html): a moving winter sky, the cards sliding in, live icons, the numbers counting up,
the hourly line under each card, the outro with the bot and channel QR codes. Data: Open-Meteo (ECMWF IFS 0.25° for Uzbekistan), hourly.
The morning build (before 12:00 Tashkent) shows today 06–21, the evening one tonight 18–09.

    python short_video.py OUT [--langs uz,ru] [--data sample.json] [--when day|night]
"""
import argparse, base64, datetime as dt, io, json, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
PROV = [('Toshkent', 'Ташкент', 41.311, 69.279), ('Toshkent viloyati', 'Ташкентская область', 41.0, 69.36), ('Andijon', 'Андижан', 40.783, 72.344),
        ('Farg‘ona', 'Фергана', 40.384, 71.784), ('Qo‘qon', 'Коканд', 40.528, 70.943), ('Namangan', 'Наманган', 40.998, 71.673), ('Sirdaryo', 'Сырдарья', 40.49, 68.78),
        ('Jizzax', 'Джизак', 40.116, 67.842), ('Samarqand', 'Самарканд', 39.655, 66.976), ('Qashqadaryo', 'Кашкадарья', 38.861, 65.79),
        ('Surxondaryo', 'Сурхандарья', 37.224, 67.278), ('Buxoro', 'Бухара', 39.768, 64.421), ('Navoiy', 'Навои', 40.103, 65.374),
        ('Xorazm', 'Хорезм', 41.55, 60.631), ('Qoraqalpog‘iston', 'Каракалпакстан', 42.461, 59.611)]
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
SHX = {'uz': dict(day='Bugun kunduzi viloyatlarda', night='Bugun tunda viloyatlarda', lead='O‘zbekistonning 15 shahri', rain='Yog‘in', snow='Qor', dry='Yog‘ingarchilik kutilmaydi', mm='mm',
                  d_main='Maks. kunduzi', n_main='Min. tunda', d_sec='Ertalab 06:00', n_sec='Kechqurun 18:00', page='O‘zbekiston viloyatlari',
                  cta='Hududingiz uchun batafsil prognoz — Telegram-botda', links='Kanal @osmon_obhavo · Bot @ObHavo_ECMWF_bot', upd='Yangilandi', src='Manba: ECMWF IFS 0.25° (Open-Meteo)'),
       'ru': dict(day='Сегодня днём по областям', night='Сегодня ночью по областям', lead='15 городов Узбекистана', rain='Дождь', snow='Снег', dry='Без осадков', mm='мм',
                  d_main='Макс. днём', n_main='Мин. ночью', d_sec='Утром в 06:00', n_sec='Вечером в 18:00', page='Регионы Узбекистана',
                  cta='Подробный прогноз для вашего региона — в Telegram-боте', links='Канал @osmon_obhavo · Бот @ObHavo_ECMWF_bot', upd='Обновлено', src='Источник: ECMWF IFS 0.25° (Open-Meteo)')}
OM = 'https://api.open-meteo.com/v1/forecast'


def model_run():
    """when the ECMWF run behind Open-Meteo's data started (for the owner's update briefing in the bot); None if unknown"""
    import requests
    try:
        r = requests.get('https://api.open-meteo.com/data/ecmwf_ifs025/static/meta.json', timeout=30)
        t = r.json().get('last_run_initialisation_time') if r.ok else None
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ') if t else None
    except Exception: return None


def fetch():
    """hourly temperature, chance of precipitation, weather code and snowfall for the 15 cities, two days (one request)"""
    import requests
    q = dict(latitude=','.join(str(p[2]) for p in PROV), longitude=','.join(str(p[3]) for p in PROV), hourly='temperature_2m,precipitation_probability,precipitation,weather_code,snowfall',
             forecast_days=2, past_days=1, timezone='Asia/Tashkent', models='ecmwf_ifs025')   # yesterday too: the change against it goes into the comment
    for k in range(6):
        try:
            r = requests.get(OM, params=q, timeout=120)
            if r.ok: return r.json()
            print('open-meteo', r.status_code, r.text[:160], flush=True)
        except Exception as e: print('open-meteo', e, flush=True)
        time.sleep(20 * (k + 1))
    sys.exit('no data from Open-Meteo')


def rows_for(js, lang, night, t0):
    hrs = [t0 + dt.timedelta(hours=k) for k in range(16)]; keys = [h.strftime('%Y-%m-%dT%H:00') for h in hrs]; out = []
    for p, j in zip(PROV, js):
        H = j['hourly']; ix = {t: n for n, t in enumerate(H['time'])}; sel = [ix[k] for k in keys if k in ix]
        tt = [float(H['temperature_2m'][n]) for n in sel]; pp = [float(H['precipitation_probability'][n] or 0) for n in sel]
        mm = sum(float((H.get('precipitation') or [0] * len(H['time']))[n] or 0) for n in sel)
        codes = [int(H['weather_code'][n] or 0) for n in sel]; sn = sum(float((H.get('snowfall') or [0] * len(H['time']))[n] or 0) for n in sel)
        code = max(set(codes), key=codes.count) if codes else 0
        if max(pp or [0]) >= 50: code = max(codes)   # rain or snow in the window: show it, not the usual cloud
        # the main value: the night's minimum / the day's maximum over EVERY hour (not only the 3-hour marks), and its hour; the second: the start of the window (06:00 / 18:00)
        ati = min(range(len(tt)), key=lambda k: tt[k]) if night else max(range(len(tt)), key=lambda k: tt[k])
        out.append(dict(name=p[0] if lang == 'uz' else p[1], main=round(tt[ati], 1), ati=ati, at=hrs[ati].strftime('%H:%M'), sec=round(tt[0], 1), hi=tt[ati], lo=tt[0],
                        p=max(pp or [0]), mm=round(mm, 1), code=code, snow=sn > 0, night=night,
                        hours=[dict(h=hrs[k].strftime('%H'), t=round(tt[k], 1), p=pp[k]) for k in range(min(len(tt), 16))]))
    return out


def season(d): return {12: 'winter', 1: 'winter', 2: 'winter', 3: 'spring', 4: 'spring', 5: 'spring', 6: 'summer', 7: 'summer', 8: 'summer'}.get(d.month, 'autumn')


def festive(d):
    """the New Year lights (the garland, the tree lights) from 15 December to 14 January"""
    return (d.month == 12 and d.day >= 15) or (d.month == 1 and d.day <= 14)


def geo():
    """Uzbekistan's outline, its regions and the 15 cities, for the cover map (lon/lat; the scene projects them)"""
    import math
    import sys; sys.path.insert(0, str(HERE.parent / 'geo')); import osmon_geo   # the ONE border set of all Osmon maps and videos
    G = osmon_geo.load(); G = dict(uz=G['uz'], adm=G['lines']['adm1']); lon0, lat0, lon1, lat1 = 55.9, 37.1, 73.2, 45.6; ky = 1 / math.cos(math.radians(41.3))
    k = min(940 / (lon1 - lon0), 600 / ((lat1 - lat0) * ky))
    return dict(uz=G['uz'], adm=G['adm'], pts=[[p[3], p[2]] for p in PROV], lon0=lon0, lat0=lat0, k=k, ky=ky, x0=(1080 - (lon1 - lon0) * k) / 2, y0=300 + (lat1 - lat0) * k * ky)


NAMES = {'uz': [p[0] for p in PROV], 'ru': [p[1] for p in PROV]}
LOC = {'uz': ['Toshkentda', 'Toshkent viloyatida', 'Andijonda', 'Farg‘onada', 'Qo‘qonda', 'Namanganda', 'Sirdaryoda', 'Jizzaxda', 'Samarqandda', 'Qashqadaryoda', 'Surxondaryoda', 'Buxoroda', 'Navoiyda', 'Xorazmda', 'Qoraqalpog‘istonda'],
       'ru': ['в Ташкенте', 'в Ташкентской области', 'в Андижане', 'в Фергане', 'в Коканде', 'в Намангане', 'в Сырдарьинской области', 'в Джизаке', 'в Самарканде', 'в Кашкадарье', 'в Сурхандарье', 'в Бухаре', 'в Навои', 'в Хорезме', 'в Каракалпакстане']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], 'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}


def deg(v): v = round(v); return ('+' if v > 0 else '−' if v < 0 else '') + f'{abs(v)}°'


def comment(js, lang, night, t0, today):
    """the meteorologist's short comment from the same data as the video: the period, the range, the precipitation, the regions, the change against yesterday"""
    R = rows_for(js, lang, night, t0)
    try: Ry = rows_for(js, lang, night, t0 - dt.timedelta(days=1))
    except ValueError: Ry = None   # no yesterday in the data
    lo = min(min(h['t'] for h in r['hours']) for r in R if r['hours']); hi = max(max(h['t'] for h in r['hours']) for r in R if r['hours'])
    tas, cold, warm = R[0], min(R, key=lambda r: min(h['t'] for h in r['hours'])), max(R, key=lambda r: max(h['t'] for h in r['hours']))
    ci, wi = R.index(cold), R.index(warm); wet = [(i, r) for i, r in enumerate(R) if r['p'] >= 40]
    end = t0 + dt.timedelta(hours=15); d2 = end.date()
    if lang == 'uz':
        head = ('🌙 Bugun tunda' if night else '☀️ Bugun kunduzi') + f' · {today.day}-{MON["uz"][today.month - 1]}' + (f'dan {d2.day}-{MON["uz"][d2.month - 1]}ga o‘tar kechasi' if night else '') + f', {t0:%H:%M}–{end:%H:%M}'
        L = [f'Viloyatlarda harorat {deg(lo)}…{deg(hi)}. Toshkentda ' + (f'tunda {deg(tas["hi"])} gacha, kechqurun {deg(tas["lo"])}.' if night else f'kunduzi {deg(tas["hi"])} gacha, ertalab {deg(tas["lo"])}.')]
        L.append(('Yog‘ingarchilik: ' + ', '.join(f'{LOC["uz"][i]} {"qor" if r["snow"] else "yomg‘ir"} ({round(r["p"])}%' + (f', {r["mm"]:.0f} mm' if r['mm'] >= 1 else '') + ')' for i, r in wet[:4]) + '.') if wet else 'Yog‘ingarchilik kutilmaydi.')
        L.append(f'Eng sovuq — {LOC["uz"][ci]} ({deg(min(h["t"] for h in cold["hours"]))}), eng iliq — {LOC["uz"][wi]} ({deg(max(h["t"] for h in warm["hours"]))}).')
    else:
        head = ('🌙 Сегодня ночью' if night else '☀️ Сегодня днём') + (f' · ночь с {today.day} на {d2.day} {MON["ru"][d2.month - 1]}' if night else f' · {today.day} {MON["ru"][today.month - 1]}') + f', {t0:%H:%M}–{end:%H:%M}'
        L = [f'По областям {deg(lo)}…{deg(hi)}. В Ташкенте ' + (f'ночью до {deg(tas["hi"])}, вечером {deg(tas["lo"])}.' if night else f'днём до {deg(tas["hi"])}, утром {deg(tas["lo"])}.')]
        L.append(('Осадки: ' + ', '.join(f'{LOC["ru"][i]} {"снег" if r["snow"] else "дождь"} ({round(r["p"])}%' + (f', {r["mm"]:.0f} мм' if r['mm'] >= 1 else '') + ')' for i, r in wet[:4]) + '.') if wet else 'Без осадков.')
        L.append(f'Холоднее всего {LOC["ru"][ci]} ({deg(min(h["t"] for h in cold["hours"]))}), теплее всего {LOC["ru"][wi]} ({deg(max(h["t"] for h in warm["hours"]))}).')
    # a real change against the same hours yesterday (Tashkent and the country's mean), from 3 degrees
    if Ry and all(r['hours'] for r in Ry):
        m = lambda RR: sum(sum(h['t'] for h in r['hours']) / len(r['hours']) for r in RR) / len(RR)
        dv = m(R) - m(Ry)
        if abs(dv) >= 3: L.append((f'Kechagiga nisbatan o‘rtacha {abs(round(dv))}° {"iliqroq" if dv > 0 else "sovuqroq"}.') if lang == 'uz' else f'По сравнению со вчера в среднем на {abs(round(dv))}° {"теплее" if dv > 0 else "холоднее"}.')
    return dict(head=head, text=' '.join(L))


def qr(url):
    import qrcode
    b = io.BytesIO(); qrcode.make(url, border=1, box_size=12).save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


def render(data, fr, chrome=None):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({'executable_path': chrome} if chrome else {})); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
        pg.goto((HERE / 'short_scene.html').as_uri()); pg.wait_for_timeout(800)
        n = pg.evaluate('d => window.init(d)', data)
        for k in range(n): pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k:04d}.jpg'), type='jpeg', quality=90)
        br.close()
    return n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--langs', default='uz,ru'); ap.add_argument('--data'); ap.add_argument('--when', choices=['day', 'night'])
    ap.add_argument('--chrome', help='a Chrome binary instead of Playwright\'s own'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=5); night = (a.when == 'night') if a.when else now.hour >= 12
    if a.data: S = json.load(open(a.data)); js, today = S['js'], dt.date.fromisoformat(S['date'])
    else: js, today = fetch(), now.date()
    t0 = dt.datetime.combine(today, dt.time(18 if night else 6)); made_loc = now   # «updated» in Tashkent time
    BR = HERE.parents[1] / 'assets' / 'brand' / 'horizon'; b64 = lambda f: 'data:image/png;base64,' + base64.b64encode((BR / f).read_bytes()).decode() if (BR / f).exists() else None
    mark, seal = b64('mark.png'), b64('seal.png')   # 22.12.2026: the brand «Горизонт» (tools/brand_horizon.py)
    sys.path.insert(0, str(HERE)); import music
    voices = {}
    for lang in a.langs.split(','):
        X = SHX[lang]; tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir()
        rows = rows_for(js, lang, night, t0); d2 = today + dt.timedelta(days=1)
        M = MON[lang]; dm = lambda d: f'{d.day}-{M[d.month - 1]}' if lang == 'uz' else f'{d.day} {M[d.month - 1]}'   # months in full (owner, 23.12)
        date = ((f'{today.day}–{dm(d2)} {d2.year}' if today.month == d2.month else f'{dm(today)} – {dm(d2)} {d2.year}') if night else f'{dm(today)} {today.year}')   # the night: both dates
        wd = f'{WD[lang][today.weekday()]} – {WD[lang][d2.weekday()]}' if night else WD[lang][today.weekday()]
        data = dict(theme='night' if night else 'day', date=date, title=X['night' if night else 'day'], period=f"{wd} · {'18:00–09:00' if night else '06:00–21:00'}", rows=rows,
                    lab=dict(rain=X['rain'], snow=X['snow'], dry=X['dry'], mm=X['mm'], main=X['n_main' if night else 'd_main'], sec=X['n_sec' if night else 'd_sec'], page=X['page'], cta=X['cta'],
                             links=X['links'], lead=X['lead'], when=f"{wd} · {'18:00–09:00' if night else '06:00–21:00'}"),
                    upd=f"{X['upd']} {dm(made_loc)} {made_loc:%H:%M} (UTC+5)", src=X['src'], season=season(today), snowAny=any(r['snow'] and r['p'] >= 30 for r in rows),
                    qr=[qr('https://t.me/ObHavo_ECMWF_bot'), qr('https://t.me/osmon_obhavo')], mark=mark, seal=seal, geo=geo(), festive=festive(today))
        if os.environ.get('OSMON_VOICED') == '1':   # the voiced film: off until the owner approves it (the demo sets it)
            # the narration first (its lengths set the timing): the opening, each city while its card is lit, the ending
            sys.path.insert(0, str(HERE.parent / 'osmon')); import narrate as NR
            if lang == 'uz':
                o_ = NR.uz_num(today.day); o_ += 'nchi' if o_[-1] in 'aeiou' else 'inchi'
                intro = f"Bugun tunda viloyatlarda eng past harorat." if night else f"Bugun, {o_} {MON['uz'][today.month - 1]}. Viloyatlarda kunduzgi eng yuqori harorat."
                city = lambda r: f"{r['name']} — {NR.uz_deg(r['main'])}" + ((', qor' if r['snow'] else ', yomg‘ir') if r['p'] >= 50 else '') + '.'
                outro = 'Batafsil prognoz — Osmon ob-havo Telegram-botida.'
            else:
                intro = "Сегодня ночью — минимальная температура по областям." if night else f"Сегодня, {NR.ORD_GEN_RU[today.day]} {MON['ru'][today.month - 1]}. Максимальная температура днём по областям."
                city = lambda r: f"{r['name']} — {NR.ru_deg(r['main'])}" + ((', снег' if r['snow'] else ', дождь') if r['p'] >= 50 else '') + '.'
                outro = 'Подробный прогноз — в Телеграм-боте «Осмон об-хаво».'
            lines = [intro] + [city(r) for r in rows] + [outro]
            durs, used = NR.speak(lines, tmp / 'vo', lang)
            tt0 = max(2.6, durs[0] + 0.9); hl0 = 1.0; PGS, starts, acc = [], [0.35], tt0   # each city lit while its own line is read (+0.15 s), each page as long as its lines
            for pg in range(0, len(rows), 5):
                hl, t = [], hl0
                for dd in durs[1 + pg:1 + min(pg + 5, len(rows))]:
                    hl.append([round(t, 3), round(t + dd + 0.15, 3)]); starts.append(acc + t + 0.08); t += dd + 0.15
                PGS.append(dict(d=round(t + 0.6, 3), hl=hl)); acc += t + 0.6
            to = max(3.6, durs[-1] + 1.2); starts.append(acc + 0.5)
            data['timing'] = dict(t0=tt0, to=to, pages=PGS)
            NR.check_no_overlap(starts, durs, gap=0.1)
            n = render(data, fr, a.chrome); music.make(str(tmp / 'm.wav'), n / 30)
            f = out / f'short_{lang}.mp4'; silent = tmp / 'v.mp4'
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%04d.jpg'), '-vf', 'format=yuv420p',
                            '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-an', str(silent)], check=True)
            NR.mix(silent, tmp / 'vo', starts, f, music=tmp / 'm.wav', music_vol=0.30)
            voices[lang] = used
        else:
            n = render(data, fr, a.chrome); music.make(str(tmp / 'm.wav'), n / 30)
            f = out / f'short_{lang}.mp4'
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%04d.jpg'), '-i', str(tmp / 'm.wav'), '-map', '0:v', '-map', '1:a', '-vf', 'format=yuv420p',
                            '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(f)], check=True)
        shutil.rmtree(tmp); print('done', f.name, f.stat().st_size // 1024, 'KB', round(n / 30, 1), 's', flush=True)
    langs = a.langs.split(','); ok = all((out / f'short_{L}.mp4').exists() for L in langs)
    json.dump(dict(made=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime('%Y-%m-%dT%H:%MZ'), date=str(today), night=night, sample=bool(a.data), ok=ok,
                   key=f"{today}_{'night' if night else 'day'}", run=None if a.data else model_run(), files={L: f'short_{L}.mp4' for L in langs}, voice=voices, comment={L: comment(js, L, night, t0, today) for L in langs}),
              open(out / 'short.json', 'w'), ensure_ascii=False)
    if not ok: sys.exit('not every language was built: no post')


if __name__ == '__main__':
    main()
