"""Osmon «Tog‘larda ob-havo / Погода в горах» — the mountains of Uzbekistan, Kazakhstan and Kyrgyzstan, three days: today, tomorrow, the day after.

Data: ECMWF IFS 0.25° (via Open-Meteo, hourly), for each place at ITS OWN HEIGHT: Open-Meteo is given the place's elevation and corrects the
temperature from the model's (smoothed) terrain to it with the standard lapse rate — a 0.25° grid cell in the mountains can be hundreds of metres
off. Nothing is invented: a value the model does not give stays empty («—»).
  · fresh snow, cm — the model's snowfall (water equivalent) × Open-Meteo's 7 cm per mm water: an ESTIMATE, marked «≈»;
  · snow depth, cm — the model's snow depth (physical depth, not its water equivalent); shown only if the model gives it;
  · snow line — from the freezing level (≈ 300 m below it), only if the model gives it.
Video: tools/mountains/mountains_scene.html (canvas, frame by frame in Chromium) → ffmpeg H.264, 1080×1920, 30 fps, 8–12 Mbit/s, Rec.709.

  python mountains.py out [--ids chimgan,shymbulak,ala_archa] [--photos DIR] [--data sample.json] [--chrome /usr/bin/google-chrome]
"""
import argparse, base64, datetime as dt, json, math, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TZ = 5
HOURLY = ['temperature_2m', 'precipitation', 'rain', 'snowfall', 'snow_depth', 'weather_code', 'cloud_cover', 'wind_speed_10m', 'wind_gusts_10m', 'freezing_level_height']
COUNTRY = {'UZ': {'uz': 'O‘zbekiston', 'ru': 'Узбекистан'}, 'KZ': {'uz': 'Qozog‘iston', 'ru': 'Казахстан'}, 'KG': {'uz': 'Qirg‘iziston', 'ru': 'Кыргызстан'}}
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],   # in full (owner, 23.12)
      'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
TX = {
    'uz': dict(title='Tog‘larda ob-havo', sub='3 kunlik prognoz', alt='m dengiz sathidan', dn='Kunduz / tun', fresh='Yangi qor', depth='Qor qalinligi', wind='Shamol',
               gust='zarbi', cloud='Bulutlilik', line='Qor chizig‘i', mm='mm', cm='sm', ms='m/s', m='m', none='yog‘insiz', snow='qor', rain='yomg‘ir', sleet='qor-yomg‘ir',
               photo='Foto', src='Manba: ECMWF IFS 0.25° (Open-Meteo) · harorat joy balandligiga keltirilgan', today='Bugun', cta='Har kuni 09:00 da'),
    'ru': dict(title='Погода в горах', sub='прогноз на 3 дня', alt='м над уровнем моря', dn='День / ночь', fresh='Свежий снег', depth='Глубина снега', wind='Ветер',
               gust='порывы', cloud='Облачность', line='Граница снега', mm='мм', cm='см', ms='м/с', m='м', none='без осадков', snow='снег', rain='дождь', sleet='снег с дождём',
               photo='Фото', src='Источник: ECMWF IFS 0.25° (Open-Meteo) · температура приведена к высоте места', today='Сегодня', cta='Каждый день в 09:00'),
}


def log(*a): print(dt.datetime.utcnow().strftime('%H:%M:%S'), *a, flush=True)


def fetch(loc, tries=4):
    import requests
    p = dict(latitude=loc['lat'], longitude=loc['lon'], elevation=loc['elev'], models='ecmwf_ifs025', hourly=','.join(HOURLY), timezone='Asia/Tashkent',
             forecast_days=4, wind_speed_unit='ms')
    for k in range(tries):
        try:
            r = requests.get('https://api.open-meteo.com/v1/forecast', params=p, timeout=60)
            if r.ok: return r.json()
            log('open-meteo', r.status_code, r.text[:200])
        except Exception as e: log('open-meteo', e)
        time.sleep(10 * (k + 1))   # a retry after a technical error
    raise SystemExit(f"no data for {loc['id']}")


def model_run():
    import requests
    try:
        t = requests.get('https://api.open-meteo.com/data/ecmwf_ifs025/static/meta.json', timeout=30).json().get('last_run_initialisation_time')
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ') if t else None
    except Exception: return None


def kind_of(code, snow, rain, cloud, wind):
    """the day's weather for the icon and the effect, from the model's weather code and amounts (never snow without snowfall)"""
    if code in (95, 96, 99): return 'storm'
    if snow >= 0.2 and rain >= 0.2: return 'sleet'
    if snow >= 0.2: return 'snow'
    if rain >= 0.2: return 'rain'
    if code in (45, 48): return 'fog'
    if wind >= 12: return 'wind'
    if cloud >= 75: return 'cloudy'
    if cloud >= 35: return 'partly'
    return 'clear'


def days(js, today):
    H = js['hourly']; t = [dt.datetime.fromisoformat(x) for x in H['time']]
    g = lambda k, i: (H.get(k) or [None] * len(t))[i]
    out = []
    for n in range(3):
        D = today + dt.timedelta(days=n)
        day = [i for i, x in enumerate(t) if x.date() == D and 6 <= x.hour <= 20]
        nig = [i for i, x in enumerate(t) if (x.date() == D and x.hour >= 21) or (x.date() == D + dt.timedelta(days=1) and x.hour <= 7)]
        whole = [i for i, x in enumerate(t) if x.date() == D]
        vals = lambda k, I: [g(k, i) for i in I if g(k, i) is not None]
        T = lambda f, I: f(vals('temperature_2m', I)) if vals('temperature_2m', I) else None
        s = lambda k: sum(vals(k, whole)) if vals(k, whole) else None
        pr, sn, rn = s('precipitation'), s('snowfall'), s('rain')   # snowfall in cm (Open-Meteo: water equivalent × 7)
        swe = (pr or 0) - (rn or 0)   # mm of water that fell as snow
        sd = vals('snow_depth', whole); depth = round(sd[-1] * 100) if sd else None   # metres of physical depth → cm, at the day's end
        cl = vals('cloud_cover', day); cloud = round(sum(cl) / len(cl)) if cl else None
        w, gu = vals('wind_speed_10m', whole), vals('wind_gusts_10m', whole)
        fl = vals('freezing_level_height', day); line = round((min(fl) - 300) / 100) * 100 if fl else None
        codes = vals('weather_code', day); code = max(codes) if codes else 0
        ptype = None if (pr or 0) < 0.2 else ('snow' if swe >= 0.7 * pr else 'rain' if (rn or 0) >= 0.7 * pr else 'sleet')
        out.append(dict(date=str(D), wd=D.weekday(), tmax=T(max, day), tmin=T(min, nig), precip=round(pr, 1) if pr is not None else None, ptype=ptype,
                        fresh=round(sn) if sn is not None else None, depth=depth, wind=round(max(w)) if w else None, gust=round(max(gu)) if gu else None,
                        cloud=cloud, line=line, kind=kind_of(code, swe if pr else 0, rn or 0, cloud or 0, max(w) if w else 0)))
    return out


def season(d):
    return {12: 'winter', 1: 'winter', 2: 'winter', 3: 'spring', 4: 'spring', 5: 'spring', 6: 'summer', 7: 'summer', 8: 'summer'}.get(d.month, 'autumn')


def deg(v): return '—' if v is None else ('+' if round(v) > 0 else '−' if round(v) < 0 else '') + f'{abs(round(v))}°'


def fmt_alt(m): return f'{m:,}'.replace(',', ' ')


def comment(P, L, today):
    """the analysis for the caption: snowfall, temperature change, wind, snow cover — across the three countries"""
    X = TX[L]; ru = L == 'ru'; nm = lambda p: p['name'][L]
    snowy = sorted([(sum(d['fresh'] or 0 for d in p['days']), p) for p in P], key=lambda x: -x[0])
    lines = []
    if snowy and snowy[0][0] >= 3:
        top = [f"{nm(p)} (≈{s} {X['cm']})" for s, p in snowy if s >= 3][:3]
        lines.append(('❄️ Снегопад: ' if ru else '❄️ Qor: ') + ', '.join(top) + '.')
    else: lines.append('❄️ Существенного снегопада не ожидается.' if ru else '❄️ Sezilarli qor yog‘ishi kutilmaydi.')
    ch = [(p['days'][2]['tmax'] - p['days'][0]['tmax'], p) for p in P if p['days'][2]['tmax'] is not None and p['days'][0]['tmax'] is not None]
    if ch:
        c, p = max(ch, key=lambda x: abs(x[0]))
        if abs(c) >= 3: lines.append((f"🌡 {nm(p)}: к {dt.date.fromisoformat(p['days'][2]['date']).day} числу {'теплее' if c > 0 else 'холоднее'} на {abs(round(c))}°." if ru
                                      else f"🌡 {nm(p)}: {dt.date.fromisoformat(p['days'][2]['date']).day}-sanaga {abs(round(c))}° {'iliqroq' if c > 0 else 'sovuqroq'}."))
        else: lines.append('🌡 Температура без резких перемен.' if ru else '🌡 Harorat keskin o‘zgarmaydi.')
    gw = max(((max(d['gust'] or 0 for d in p['days']), p) for p in P), key=lambda x: x[0])
    if gw[0] >= 15: lines.append(f"💨 Порывы ветра до {gw[0]} м/с — {nm(gw[1])}." if ru else f"💨 Shamol {gw[0]} m/s gacha kuchayadi — {nm(gw[1])}.")
    dp = [(p['days'][0]['depth'], p) for p in P if p['days'][0]['depth'] is not None]
    if dp:
        lines.append(('🏔 Снежный покров по модели: ' if ru else '🏔 Modeldagi qor qoplami: ') + ', '.join(f"{nm(p)} {d} {X['cm']}" for d, p in dp) + '.')
    return lines


def render(data, fr, chrome=None):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({'executable_path': chrome} if chrome else {})); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
        pg.goto((HERE / 'mountains_scene.html').as_uri()); pg.wait_for_timeout(500)
        n = pg.evaluate('d => window.init(d)', data); pg.wait_for_function('window.ready === true', timeout=60000)
        for k in range(n):
            pg.evaluate(f'window.frame({k})'); pg.screenshot(path=str(fr / f'{k:04d}.jpg'), type='jpeg', quality=94)
        br.close()
    return n


def b64(p, mime='image/jpeg'): return f'data:{mime};base64,' + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--ids', default='chimgan,shymbulak,ala_archa'); ap.add_argument('--photos', default='photos')
    ap.add_argument('--data'); ap.add_argument('--chrome'); ap.add_argument('--langs', default='uz,ru')
    ap.add_argument('--groups', default='all', help='all,UZ,KZ,KG: one film per group (the bot lets the user pick a country)'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); ph = pathlib.Path(a.photos)
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ); today = now.date()
    LOC = {x['id']: x for x in json.load(open(HERE / 'locations.json'))['locations']}
    meta = json.load(open(ph / 'photos.json')) if (ph / 'photos.json').exists() else {}
    if a.data: S = json.load(open(a.data)); today = dt.date.fromisoformat(S['today']); P = S['places']; run = S.get('run')
    else:
        P = []
        ids = [x['id'] for x in LOC.values()] if a.ids == 'ALL' else a.ids.split(',')
        for i in ids:
            L = LOC[i]; js = fetch(L); log(i, 'grid elevation used by Open-Meteo:', js.get('elevation'), 'm; place:', L['elev'], 'm')
            P.append(dict(id=i, country=L['country'], name=L['name'], elev=L['elev'], days=days(js, today), grid=js.get('elevation')))
        run = model_run()
    sea = season(today)
    for p in P:   # the photo of this season (or the nearest one we have), with its credit
        f = next((ph / f"{p['id']}_{s}.jpg" for s in [sea, 'winter', 'spring', 'autumn', 'summer'] if (ph / f"{p['id']}_{s}.jpg").exists()), None)
        p['photo'] = f.name if f else None; m = meta.get(p['photo'], {}); p['credit'] = f"{m.get('author', '?')} · {m.get('license', '?')} · Wikimedia Commons"
    BR = ROOT / 'assets' / 'brand' / 'horizon'
    P_all = [p for p in P if p['photo']]   # a place without a photo yet is left out of the film (logged)
    for p in P:
        if not p['photo']: log('no photo yet:', p['id'])
    for grp in a.groups.split(','):
     PG = P_all if grp == 'all' else [p for p in P_all if p['country'] == grp]
     if not PG: continue
     for L in a.langs.split(','):
          X = TX[L]; d3 = today + dt.timedelta(days=2)
          rng = f"{today.day}–{d3.day} {MON[L][d3.month - 1]}" if today.month == d3.month else f"{today.day} {MON[L][today.month - 1]} – {d3.day} {MON[L][d3.month - 1]}"
          if L == 'uz': rng = f"{today.day}–{d3.day}-{MON[L][d3.month - 1]}" if today.month == d3.month else f"{today.day}-{MON[L][today.month - 1]} – {d3.day}-{MON[L][d3.month - 1]}"
          places = []
          for p in PG:
              places.append(dict(view=LOC.get(p['id'], {}).get('view', {}), country=COUNTRY[p['country']][L], name=p['name'][L], alt=f"{fmt_alt(p['elev'])} {X['alt']}", photo=b64(ph / p['photo']) if p['photo'] else None,
                                 credit=f"{X['photo']}: {p['credit']}", days=[dict(d, label=WD[L][d['wd']], dlabel=f"{dt.date.fromisoformat(d['date']):%d.%m.%Y}",
                                                                                 t=f"{deg(d['tmax'])} / {deg(d['tmin'])}") for d in p['days']]))
          data = dict(lang=L, X=X, range=rng, places=places, per=7.0 if len(PG) > 6 else 8.0, mark=b64(BR / 'mark.png', 'image/png'), seal=b64(BR / 'seal.png', 'image/png'))
          tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir(); t0 = time.time()
          n = render(data, fr, a.chrome); log(L, n, 'frames in', round(time.time() - t0), 's')
          f = out / f'mountains_{grp}_{L}.mp4'
          # Full HD 9:16, H.264 High, 30 fps, 10 Mbit/s (max 12), Rec.709 tags; the same settings for both languages
          subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%04d.jpg'),
                          '-vf', 'scale=1080:1920:flags=lanczos:out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow',
                          '-b:v', '10M', '-maxrate', '12M', '-bufsize', '20M', '-g', '60', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                          '-color_range', 'tv', '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', '-movflags', '+faststart', '-an', str(f)], check=True)
          shutil.rmtree(tmp); log('done', f.name, f.stat().st_size // 1024, 'KB', round(n / 30, 1), 's')
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), today=str(today), run=run, sample=bool(a.data), places=P,
                   comment={L: comment(P, L, today) for L in a.langs.split(',')},
                   credits=sorted({p['credit'] for p in P if p.get('photo')}), groups=a.groups.split(',')), open(out / 'mountains.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
