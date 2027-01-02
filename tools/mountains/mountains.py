"""Osmon «Tog‘larda ob-havo / Погода в горах» — the mountains of Uzbekistan, Kazakhstan and Kyrgyzstan, three days: today, tomorrow, the day after.

Data: ECMWF IFS 0.1° open data, read directly from data.ecmwf.int (tools/ecmwf/ifs.py; 0.25° only if 0.1° is missing), for each place at its
nearest 0.1° grid node and at ITS OWN HEIGHT (the temperature corrected from the model's terrain, 'z', with 6.5 °C/km). Details: ifs_days().
Nothing is invented: a value the model does not give stays empty («—»). The 0.1° files have no freezing level: no snow line.
Video: tools/mountains/mountains_scene.html (canvas drawn in 4K, frame by frame in Chromium) → ffmpeg H.264 1080×1920, 30 fps, CRF 21, yuv420p,
Rec.709, no audio, faststart — ONE film per language: Uzbekistan → Kazakhstan → Kyrgyzstan (owner, 23.12: not a film per country).
  · snow depth is shown only where the model's terrain is within 400 m of the place (otherwise its snow lies on other ground).

  python mountains.py out [--ids chimgan,shymbulak,ala_archa] [--photos DIR] [--data sample.json] [--chrome /usr/bin/google-chrome]
"""
import argparse, base64, datetime as dt, json, math, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TZ = 5
HOURLY = ['temperature_2m', 'precipitation', 'rain', 'snowfall', 'snow_depth', 'weather_code', 'cloud_cover', 'wind_speed_10m', 'wind_gusts_10m', 'freezing_level_height']
SECTION = {'UZ': {'uz': 'O‘zbekiston tog‘lari', 'ru': 'Горы Узбекистана'}, 'KZ': {'uz': 'Qozog‘iston tog‘lari', 'ru': 'Горы Казахстана'},
           'KG': {'uz': 'Qirg‘iziston tog‘lari', 'ru': 'Горы Кыргызстана'}}
COUNTRY = {'UZ': {'uz': 'O‘zbekiston', 'ru': 'Узбекистан'}, 'KZ': {'uz': 'Qozog‘iston', 'ru': 'Казахстан'}, 'KG': {'uz': 'Qirg‘iziston', 'ru': 'Кыргызстан'}}
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],   # in full (owner, 23.12)
      'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
TX = {
    'uz': dict(title='Tog‘larda ob-havo', sub='3 kunlik prognoz', alt='m dengiz sathidan', dn='Kunduz / tun', fresh='Yangi qor', depth='Qor qalinligi', wind='Shamol',
               gust='Kuchayishi {g} gacha', cloud='Bulutlilik', line='Qor chizig‘i', mm='mm', cm='sm', ms='m/s', m='m', none='Yog‘insiz', snow='qor', rain='yomg‘ir', sleet='qor-yomg‘ir',
               photo='Foto', src='Manba: ECMWF Open Data, IFS 0,1° · harorat joy balandligiga keltirilgan', today='Bugun', cta='Har kuni 09:00 da'),
    'ru': dict(title='Погода в горах', sub='прогноз на 3 дня', alt='м над уровнем моря', dn='День / ночь', fresh='Свежий снег', depth='Глубина снега', wind='Ветер',
               gust='Порывы до {g}', cloud='Облачность', line='Граница снега', mm='мм', cm='см', ms='м/с', m='м', none='Без осадков', snow='снег', rain='дождь', sleet='снег с дождём',
               photo='Фото', src='Источник: ECMWF Open Data, IFS 0,1° · температура приведена к высоте места', today='Сегодня', cta='Каждый день в 09:00'),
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


def ifs_days(locs, today):
    """the three days from ECMWF IFS 0.1° open data (0.25° if 0.1° is missing), at each place's nearest grid node, corrected to its height.
    tmax/tmin: the model's 3-hour max/min of 2 m temperature (mx2t3/mn2t3) — day 06–21, night 21–09 local — + 6.5 °C/km × (model terrain − place);
    precipitation and snowfall: the accumulations' 3-hour increments, each counted on the local day of its middle; fresh snow ≈ 1 cm per mm of
    water (10:1, an estimate «≈»); snow depth: sd (water equivalent) / rsn (density) at the day's last step, shown only where the model terrain is
    within 400 m of the place; wind: the 3-hourly 10 m speed (max), gusts: 10fg; cloud: tcc by day."""
    sys.path.insert(0, str(ROOT / 'tools' / 'ecmwf')); import ifs, numpy as np
    t0 = dt.datetime.combine(today, dt.time(0)) - dt.timedelta(hours=TZ); t1 = t0 + dt.timedelta(days=3, hours=9)
    pts = [(l['lat'], l['lon']) for l in locs]; params = ['mx2t3', 'mn2t3', '10u', '10v', '10fg', 'tcc', 'tp', 'sf', 'sd', 'rsn']
    for res in ('0p1', '0p25'):
        try:
            run, st = ifs.latest_run(t1, res=res, from_utc=t0); log('ECMWF IFS', res, f'{run:%Y-%m-%d %H}z', st[0], '…', st[-1])
            F = ifs.points(run, st, params, pts, res, alias={'10fg': ['10fg', '10fg3']}); Z = ifs.orography(run, pts, res); break
        except Exception as e: log('ECMWF IFS', res, 'failed:', e)
    else: raise SystemExit('no ECMWF IFS data')
    valid = [run + dt.timedelta(hours=x) for x in st]; loc_t = [v + dt.timedelta(hours=TZ) for v in valid]
    P = []
    for j, l in enumerate(locs):
        dz = (Z[j] - l['elev']) if Z is not None else 0.0; corr = 0.0065 * dz   # warmer below the model's terrain, colder above it
        out = []
        for n in range(3):
            D = today + dt.timedelta(days=n)
            iv = [(k, loc_t[k] - dt.timedelta(hours=1.5)) for k in range(1, len(st))]   # each 3-hour interval and its middle (local)
            dayk = [k for k, m in iv if m.date() == D and 6 <= m.hour < 21]
            nigk = [k for k, m in iv if (m.date() == D and m.hour >= 21) or (m.date() == D + dt.timedelta(days=1) and m.hour < 9)]
            allk = [k for k, m in iv if m.date() == D]
            f = lambda p, K: [F[p][k][j] for k in K if not np.isnan(F[p][k][j])]
            tx = f('mx2t3', dayk); tn = f('mn2t3', nigk)
            inc = lambda p: sum(max(0.0, F[p][k][j] - F[p][k - 1][j]) for k in allk if not np.isnan(F[p][k][j]) and not np.isnan(F[p][k - 1][j])) * 1000   # m → mm
            pr, swe = inc('tp'), inc('sf'); rn = max(0.0, pr - swe)
            pts_d = [k for k in range(len(st)) if loc_t[k].date() == D]
            ws = [math.hypot(F['10u'][k][j], F['10v'][k][j]) for k in pts_d if not np.isnan(F['10u'][k][j])]
            gu = f('10fg', pts_d); cl = [100 * F['tcc'][k][j] for k in pts_d if 9 <= loc_t[k].hour <= 18 and not np.isnan(F['tcc'][k][j])]
            last = max(pts_d) if pts_d else None; sd, rs = (F['sd'][last][j], F['rsn'][last][j]) if last is not None else (np.nan, np.nan)
            depth = None if np.isnan(sd) or np.isnan(rs) or rs <= 0 or abs(dz) > 400 else round(sd * 1000 / rs * 100)
            ptype = None if pr < 0.2 else ('snow' if swe >= 0.7 * pr else 'rain' if rn >= 0.7 * pr else 'sleet')
            cloud = round(sum(cl) / len(cl)) if cl else None
            out.append(dict(date=str(D), wd=D.weekday(), tmax=max(tx) - 273.15 + corr if tx else None, tmin=min(tn) - 273.15 + corr if tn else None,
                            precip=round(pr, 1), ptype=ptype, fresh=round(swe), depth=depth, wind=round(max(ws)) if ws else None, gust=round(max(gu)) if gu else None,
                            cloud=cloud, line=None, kind=kind_of(0, swe if pr >= 0.2 else 0, rn if pr >= 0.2 else 0, cloud or 0, max(ws) if ws else 0)))
        log(l['id'], f"model terrain {Z[j]:.0f} m, place {l['elev']} m → {corr:+.1f} °C" if Z is not None else 'no terrain')
        P.append(dict(id=l['id'], country=l['country'], name=l['name'], elev=l['elev'], days=out, grid=float(Z[j]) if Z is not None else None))
    return P, f'{run:%Y-%m-%dT%H}:00Z', res


INFO = {'uz': 'ℹ️ Manba: {src}. Osmon ob havo — mustaqil axborot loyihasi. Ma’lumotlar sonli meteorologik modellar asosida tayyorlangan. Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.',
        'ru': 'ℹ️ Источник: {src}. Osmon ob havo — независимый информационный проект. Данные подготовлены на основе численных метеорологических моделей. За достоверной информацией обращайтесь в Узгидромет.'}
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'
CREDITS = 'https://github.com/otabekvafoev92-del/ob-havo-ecmwf/blob/mountains/credits.md'


def captions(P, today, res, run):
    """the analysis under the film: ru, uz, and both in one (≤ 1024); the photo credits by a link (CC BY / BY-SA ask for the author and licence)"""
    import html, re
    e = html.escape; d3 = today + dt.timedelta(days=2); g = '0,1°' if res == '0p1' else '0,25°'
    rt = dt.datetime.fromisoformat(run.replace('Z', '')) + dt.timedelta(hours=TZ) if run else None
    src = {'ru': f"ECMWF Open Data, IFS {g}" + (f", прогон {rt.day} {MON['ru'][rt.month - 1]} {rt:%H:%M} по Ташкенту" if rt else ''), 'uz': f"ECMWF Open Data, IFS {g}" + (f", {rt.day}-{MON['uz'][rt.month - 1]} {rt:%H:%M} hisobi" if rt else '')}
    rng = {'ru': f"{today.day}–{d3.day} {MON['ru'][d3.month - 1]}", 'uz': f"{today.day}–{d3.day}-{MON['uz'][d3.month - 1]}"}
    head = {L: f"🏔 {TX[L]['title']} · {rng[L]}" for L in ('ru', 'uz')}
    ph = {'ru': f'📷 Фото: Wikimedia Commons — <a href="{CREDITS}">авторы и лицензии</a>', 'uz': f'📷 Foto: Wikimedia Commons — <a href="{CREDITS}">mualliflar va litsenziyalar</a>'}
    tl = lambda h: len(html.unescape(re.sub(r'<[^>]+>', '', h)).encode('utf-16-le')) // 2
    lines = {L: comment(P, L, today) for L in ('ru', 'uz')}
    one, both = {}, None
    for L in ('ru', 'uz'):
        for n in range(len(lines[L]), 0, -1):
            one[L] = f"<b>{e(head[L])}</b>\n<blockquote>{e(chr(10).join(lines[L][:n]))}</blockquote>\n{ph[L]}\n<blockquote expandable>{e(INFO[L].format(src=src[L]))}</blockquote>\n{FOOT}"
            if tl(one[L]) <= 1024: break
    for n in range(3, 0, -1):
        both = ('\n\n'.join(f"<b>{e(head[L])}</b>\n<blockquote>{e(chr(10).join(lines[L][:n]))}</blockquote>" for L in ('uz', 'ru')) + f"\n\n{ph['ru']}\n\n<blockquote expandable>" +
                '\n\n'.join(e(INFO[L].format(src=src[L])) for L in ('uz', 'ru')) + f"</blockquote>\n{FOOT}")
        if tl(both) <= 1024: break
    return dict(caption=both, caption_len=tl(both), caption_one=one)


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


def narration(PG, L):
    """the spoken lines: an opening, one line per place (today's day maximum and night minimum, the fresh snow of the three days, strong gusts), an ending —
    every number from the same model values the film shows"""
    import narrate as NR
    ru = L == 'ru'; out = ['Погода в горах на три дня.' if ru else 'Tog‘larda uch kunlik ob-havo.']
    for p in PG:
        d = p['days'][0]; e = int(round(p['elev'] / 10) * 10); nm = p['name'][L]
        if ru:
            s = f"{nm}, высота {NR.ru_num(e)} {NR.ru_plural(e, 'метр', 'метра', 'метров')}."
            if d['tmax'] is not None and d['tmin'] is not None: s += f" Сегодня днём {NR.ru_deg(d['tmax'])}, ночью {NR.ru_deg(d['tmin'])}."
        else:
            s = f"{nm}, {NR.uz_num(e)} metr balandlikda."
            if d['tmax'] is not None and d['tmin'] is not None: s += f" Bugun kunduzi {NR.uz_deg(d['tmax'])}, tunda {NR.uz_deg(d['tmin'])}."
        fr_ = sum(x['fresh'] or 0 for x in p['days']); gu = max(x['gust'] or 0 for x in p['days'])
        if fr_ >= 3: s += (f" Свежий снег за три дня — {NR.ru_num(fr_)} {NR.ru_plural(fr_, 'сантиметр', 'сантиметра', 'сантиметров')}." if ru
                           else f" Uch kunda {NR.uz_num(fr_)} santimetrgacha yangi qor.")
        if gu >= 15: s += (f" Порывы ветра — {NR.ru_num(gu)} {NR.ru_plural(gu, 'метр', 'метра', 'метров')} в секунду." if ru
                           else f" Shamol sekundiga {NR.uz_num(gu)} metrgacha kuchayadi.")
        out.append(s)
    out.append('Подробнее — в Телеграм-боте «Осмон об-хаво».' if ru else 'Batafsil — Osmon ob-havo Telegram-botida.')
    return out


def render(data, fr, chrome=None, only=None):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({'executable_path': chrome} if chrome else {})); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
        pg.goto((HERE / 'mountains_scene.html').as_uri()); pg.wait_for_timeout(500)
        n = pg.evaluate('d => window.init(d)', data); pg.wait_for_function('window.ready === true', timeout=60000)
        for k in (only if only is not None else range(n)):
            u = pg.evaluate(f"(window.frame({k}), document.getElementById('c').toDataURL('image/jpeg', 0.93))")   # the 4K canvas itself
            (fr / f'{k:04d}.jpg').write_bytes(base64.b64decode(u.split(',', 1)[1]))
        br.close()
    return n


def b64(p, mime='image/jpeg'): return f'data:{mime};base64,' + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--ids', default='chimgan,shymbulak,ala_archa'); ap.add_argument('--photos', default='photos')
    ap.add_argument('--data'); ap.add_argument('--chrome'); ap.add_argument('--crf', type=int, default=22); ap.add_argument('--frames', help='test: only these frames, as PNG stills'); ap.add_argument('--langs', default='uz,ru')
    ap.add_argument('--groups', default='all', help='all,UZ,KZ,KG: one film per group (the bot lets the user pick a country)'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); ph = pathlib.Path(a.photos)
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ); today = now.date()
    LOC = {x['id']: x for x in json.load(open(HERE / 'locations.json'))['locations']}
    meta = json.load(open(ph / 'photos.json')) if (ph / 'photos.json').exists() else {}
    if a.data: S = json.load(open(a.data)); today = dt.date.fromisoformat(S['today']); P = S['places']; run = S.get('run'); res = S.get('res', '0p1')
    else:
        ids = [x['id'] for x in LOC.values()] if a.ids == 'ALL' else a.ids.split(',')
        P, run, res = ifs_days([LOC[i] for i in ids], today)
    sea = season(today)
    order = {'UZ': 0, 'KZ': 1, 'KG': 2}; P.sort(key=lambda p: order.get(p['country'], 9))   # Uzbekistan → Kazakhstan → Kyrgyzstan
    for p in P:   # the photo of this season (or the nearest one we have), with its credit
        f = next((ph / f"{p['id']}_{s}.jpg" for s in [sea, 'winter', 'spring', 'autumn', 'summer'] if (ph / f"{p['id']}_{s}.jpg").exists()), None)
        p['photo'] = f.name if f else None; m = meta.get(p['photo'], {}); p['credit'] = f"{m.get('author', '?')} · {m.get('license', '?')} · Wikimedia Commons"
    BR = ROOT / 'assets' / 'brand' / 'horizon'
    P_all = [p for p in P if p['photo']]   # a place without a photo yet is left out of the film (logged)
    for p in P:
        if not p['photo']: log('no photo yet:', p['id'])
    sys.path.insert(0, str(ROOT / 'tools' / 'osmon')); sys.path.insert(0, str(ROOT / 'tools' / 'short')); import narrate as NR, music
    voice_used = {}
    for grp in a.groups.split(','):
     PG = P_all if grp == 'all' else [p for p in P_all if p['country'] == grp]
     if not PG: continue
     for L in a.langs.split(','):
          X = dict(TX[L]); d3 = today + dt.timedelta(days=2)
          if res != '0p1': X['src'] = X['src'].replace('0,1°', '0,25°')   # the reserve grid is named as such
          rng = f"{today.day}–{d3.day} {MON[L][d3.month - 1]}" if today.month == d3.month else f"{today.day} {MON[L][today.month - 1]} – {d3.day} {MON[L][d3.month - 1]}"
          if L == 'uz': rng = f"{today.day}–{d3.day}-{MON[L][d3.month - 1]}" if today.month == d3.month else f"{today.day}-{MON[L][today.month - 1]} – {d3.day}-{MON[L][d3.month - 1]}"
          places = []
          for p in PG:
              places.append(dict(view=LOC.get(p['id'], {}).get('view', {}), country=COUNTRY[p['country']][L], section=SECTION[p['country']][L], name=p['name'][L], alt=f"{fmt_alt(p['elev'])} {X['alt']}", photo=b64(ph / p['photo']) if p['photo'] else None,
                                 credit=f"{X['photo']}: {p['credit']}", days=[dict(d, label=WD[L][d['wd']], dlabel=(lambda x: f"{x.day}-{MON[L][x.month - 1]}" if L == 'uz' else f"{x.day} {MON[L][x.month - 1]}")(dt.date.fromisoformat(d['date'])),
                                                                                 t=f"{deg(d['tmax'])} / {deg(d['tmin'])}") for d in p['days']]))
          data = dict(lang=L, X=X, range=rng, places=places, per=6.5 if len(PG) > 6 else 8.0, mark=b64(BR / 'mark.png', 'image/png'), seal=b64(BR / 'seal.png', 'image/png'))
          tmp = pathlib.Path(tempfile.mkdtemp()); fr = tmp / 'f'; fr.mkdir(); t0 = time.time()
          voiced = not a.frames and os.environ.get('OSMON_VOICED') == '1'   # off until the owner approves the voiced film (the demo sets it)
          if voiced:   # the narration (the owner, 02.01.2027: voice + quiet music); each place is read while it is on screen, its time fits the voice
              lines = narration(PG, L); durs, used = NR.speak(lines, tmp / 'vo', L); voice_used[L] = used
              data['intro'] = max(1.6, durs[0] + 0.9); data['per'] = max(data['per'], max(durs[1:-1]) + 1.4); data['outro'] = max(2.6, durs[-1] + 1.2)
              starts = [0.3] + [data['intro'] + i * data['per'] + 0.6 for i in range(len(PG))] + [data['intro'] + len(PG) * data['per'] + 0.4]
              NR.check_no_overlap(starts, durs)
          if a.frames:   # a test: a few stills, no film
              render(data, out, a.chrome, [int(x) for x in a.frames.split(',')])
              for x in a.frames.split(','): (out / f'{int(x):04d}.jpg').rename(out / f'still_{L}_{int(x):04d}.jpg')
              continue
          n = render(data, fr, a.chrome); log(L, n, 'frames in', round(time.time() - t0), 's')
          f = out / f'mountains_{grp}_{L}.mp4'; final = f
          if voiced: f = tmp / 'silent.mp4'
          # 4K frames → Full HD 9:16, H.264 High, 30 fps, yuv420p, Rec.709, no audio, faststart. Quality first: CRF 22; if the film is over 19.5 MB
          # (Telegram takes a file by URL only up to 20 MB), it is encoded again in two passes to just under 19.5 MB — the best quality that size allows.
          base = ['ffmpeg', '-y', '-v', 'error', '-framerate', '30', '-i', str(fr / '%04d.jpg'), '-vf', 'scale=1080:1920:flags=lanczos:out_color_matrix=bt709,format=yuv420p',
                  '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slower', '-g', '60', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                  '-color_range', 'tv', '-an']
          tail = ['-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', '-movflags', '+faststart']
          subprocess.run(base + ['-crf', str(a.crf)] + tail + [str(f)], check=True)
          if f.stat().st_size > (17.5e6 if voiced else 19.5e6):   # the voice track (≈ 2 MB) must fit too
              br = int((17.0e6 if voiced else 19.0e6) * 8 / (n / 30) / 1000); log('over 19.5 MB at CRF', a.crf, f'→ two passes at {br} kbit/s')
              pl = str(tmp / 'pass')
              subprocess.run(base + ['-b:v', f'{br}k', '-pass', '1', '-passlogfile', pl, '-f', 'mp4', '/dev/null'], check=True)
              subprocess.run(base + ['-b:v', f'{br}k', '-maxrate', f'{int(br * 1.6)}k', '-bufsize', f'{br * 3}k', '-pass', '2', '-passlogfile', pl] + tail + [str(f)], check=True)
          if voiced:
              music.make(str(tmp / 'm.wav'), n / 30); NR.mix(f, tmp / 'vo', starts, final, music=tmp / 'm.wav', music_vol=0.30); f = final
          shutil.rmtree(tmp); log('done', f.name, f.stat().st_size // 1024, 'KB', round(n / 30, 1), 's')
    caps = captions(P, today, res, run)
    (out / 'credits.md').write_text('# Osmon · Погода в горах — фото / Tog‘larda ob-havo — foto\n\nWikimedia Commons:\n\n' +
                                    '\n'.join(f"- {p['name']['ru']} / {p['name']['uz']}: {p['credit']}" for p in P if p.get('photo')) + '\n')
    json.dump(dict(caps, made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), today=str(today), run=run, res=res, sample=bool(a.data), places=P,
                   comment={L: comment(P, L, today) for L in a.langs.split(',')},
                   credits=sorted({p['credit'] for p in P if p.get('photo')}), groups=a.groups.split(','), voice=voice_used), open(out / 'mountains.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
