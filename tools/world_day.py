"""The world's weather of one day: the hottest, the coldest, the wettest, the snowiest and the windiest place on the planet
(Open-Meteo, the day's model analysis/forecast at ~620 cities and known extreme spots), plus the day's notable events
(tools/world_day_news.json: hand-written, with their sources), on a world map, one after another.
Usage: python3 tools/world_day.py OUTDIR YYYY-MM-DD [uz,ru]  → OUTDIR/world_<lang>.mp4, OUTDIR/world.json"""
import json, math, pathlib, subprocess, sys, tempfile, shutil, time, datetime as dt
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'prob'))
from brand import mark  # noqa: E402
from enso_video import fig_new, to_img, fade, W, H, DPI, FPS, NAVY, AMBER  # noqa: E402

# spots where the extremes usually are, which the city list misses
EXTRA = [('Oymyakon', 'Оймякон', 63.46, 142.79), ('Verkhoyansk', 'Верхоянск', 67.55, 133.39), ('Norilsk', 'Норильск', 69.35, 88.20),
         ('Yakutsk', 'Якутск', 62.03, 129.73), ('Vostok (Antarktida)', 'Восток (Антарктида)', -78.46, 106.84), ('Amundsen–Scott', 'Амундсен-Скотт', -89.99, 0.0),
         ('Summit (Grenlandiya)', 'Саммит (Гренландия)', 72.58, -38.46), ('Eureka (Kanada)', 'Юрика (Канада)', 79.99, -85.93),
         ('Alice Springs', 'Алис-Спрингс', -23.70, 133.88), ('Marble Bar', 'Марбл-Бар', -21.17, 119.75), ('Oodnadatta', 'Уднадатта', -27.55, 135.45),
         ('Kalahari', 'Калахари', -24.0, 21.5), ('Atakama', 'Атакама', -23.5, -68.5), ('Chaco (Paragvay)', 'Чако (Парагвай)', -22.0, -60.5),
         ('Cherrapunji', 'Черрапунджи', 25.28, 91.72), ('Mawsynram', 'Маусинрам', 25.30, 91.58), ('Mt Washington', 'Маунт-Вашингтон', 44.27, -71.30),
         ('Farer orollari', 'Фарерские острова', 62.0, -6.8), ('Reykjavik', 'Рейкьявик', 64.13, -21.9), ('Patagoniya', 'Патагония', -50.0, -73.0),
         ('Tasmaniya', 'Тасмания', -42.0, 146.5), ('Yangi Zelandiya Alplari', 'Новозеландские Альпы', -43.6, 170.2), ('Alyaska', 'Аляска', 61.2, -146.0),
         ('Kamchatka', 'Камчатка', 56.0, 160.0), ('Xokkaydo', 'Хоккайдо', 43.5, 142.5), ('Alp tog‘lari', 'Альпы', 46.5, 9.5), ('Norvegiya qirg‘og‘i', 'Побережье Норвегии', 62.5, 6.0),
         ('Sahroi Kabir', 'Сахара', 23.0, 10.0), ('Arabiston', 'Аравия', 21.0, 49.0), ('Dashti Lut', 'Деште-Лут', 30.0, 59.0)]

TX = {
    'uz': dict(title='Dunyoda ob-havo', sub='{d}', head='Dunyoda ob-havo · {d}',
               hot='Eng issiq', cold='Eng sovuq', wet='Eng ko‘p yog‘in', snow='Eng ko‘p qor', wind='Eng kuchli shamol',
               mm='mm', cm='sm qor', ms='m/s gacha', months=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
               src='Ma’lumot: modellar (Open-Meteo: ECMWF, GFS, ICON), {s}', more='Kundalik prognoz — kanalda va botda', news='Kun voqealari'),
    'ru': dict(title='Погода в мире', sub='{d}', head='Погода в мире · {d}',
               hot='Самое жаркое', cold='Самое холодное', wet='Больше всего осадков', snow='Больше всего снега', wind='Самый сильный ветер',
               mm='мм', cm='см снега', ms='м/с в порывах', months=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
               src='Данные: модели (Open-Meteo: ECMWF, GFS, ICON), {s}', more='Ежедневный прогноз — в канале и боте', news='События дня'),
}
COL = {'hot': '#e8452c', 'cold': '#4ea3ff', 'wet': '#2bb3a8', 'snow': '#c9b8ff', 'wind': '#f5b041', 'news': '#ff7a59'}
ICON = {'hot': '☀', 'cold': '❄', 'wet': '☂', 'snow': '❄', 'wind': '≋', 'news': '!'}


def points():
    g = json.load(open(ROOT / 'prob' / 'geo_world.json'))['places']
    P = [dict(uz=p['en'], ru=p.get('ru') or p['en'], lat=p['lat'], lon=p['lon']) for p in g]
    P += [dict(uz=a, ru=b, lat=la, lon=lo) for a, b, la, lo in EXTRA]
    return P


def fetch(P, day):
    import requests
    out = []
    for i in range(0, len(P), 50):  # 100 per call kept timing out (Dec 8-9); smaller batches answer faster
        ch = P[i:i + 50]
        url = 'https://api.open-meteo.com/v1/forecast'
        q = dict(latitude=','.join(f"{p['lat']:.2f}" for p in ch), longitude=','.join(f"{p['lon']:.2f}" for p in ch),
                 daily='temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,wind_gusts_10m_max', wind_speed_unit='ms',
                 timezone='auto', start_date=day, end_date=day)
        r = None
        for a in range(4):
            try:
                r = requests.get(url, params=q, timeout=90)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                print('open-meteo', i, 'try', a, type(e).__name__, flush=True); r = None; time.sleep(15 * (a + 1)); continue
            if r.status_code == 429: time.sleep(30); continue
            r.raise_for_status(); break
        if r is None or r.status_code != 200:
            print('open-meteo: skip batch', i, flush=True); continue  # a few missing places still leave the world's extremes
        j = r.json(); j = j if isinstance(j, list) else [j]
        for p, x in zip(ch, j):
            d = x.get('daily') or {}
            v = lambda k: (d.get(k) or [None])[0]
            out.append(dict(p, tmax=v('temperature_2m_max'), tmin=v('temperature_2m_min'), pr=v('precipitation_sum'), sn=v('snowfall_sum'), gu=v('wind_gusts_10m_max')))
        time.sleep(1.5)
    if len(out) < len(P) // 3: raise SystemExit(f'open-meteo: only {len(out)} of {len(P)} places')
    return out


def extremes(R):
    def best(key, f, rev=True):
        c = [r for r in R if r.get(key) is not None]
        return sorted(c, key=lambda r: r[key], reverse=rev)[0] if c else None
    used, out = set(), []  # each category its own place, so five different corners of the world
    for k, key, rev in (('hot', 'tmax', True), ('cold', 'tmin', False), ('wet', 'pr', True), ('snow', 'sn', True), ('wind', 'gu', True)):
        c = sorted([r for r in R if r.get(key) is not None and (round(r['lat']), round(r['lon'])) not in used], key=lambda r: r[key], reverse=rev)
        if c: used.add((round(c[0]['lat']), round(c[0]['lon']))); out.append((k, c[0]))
    return out


def fmt(lang, v, plus=True):
    s = f"{v:.0f}" if abs(v) >= 10 else f"{v:.1f}"
    if plus and v > 0: s = '+' + s
    s = s.replace('-', '−')
    return s.replace('.', ',') if lang == 'ru' else s


def world_rings():
    b = json.load(open(ROOT / 'site' / 'borders.json'))
    return [np.asarray(r, float).reshape(-1, 2) / 20.0 for r in b if len(r) >= 8]


def base_map(X, dtxt, rings):
    fig = fig_new('#0a1f3d')
    fig.patches.append(matplotlib.patches.Rectangle((0, 1 - 96 / H), 1, 96 / H, transform=fig.transFigure, color='#071733', zorder=0))
    mark(fig, 46 / W, 1 - 48 / H, 46)
    fig.text(82 / W, 1 - 48 / H, 'osmon', fontsize=26, fontweight='bold', color='white', va='center')
    fig.text(240 / W, 1 - 48 / H, X['head'].format(d=dtxt), fontsize=24, fontweight='bold', color='white', va='center')
    ax = fig.add_axes([0, 0, 1, 1 - 96 / H]); ax.set_xlim(-180, 180); ax.set_ylim(-60, 84); ax.axis('off'); ax.set_aspect('auto')
    for r in rings: ax.fill(r[:, 0], r[:, 1], color='#1c3a66', ec='#3f6496', lw=0.5)
    return fig, ax


def project(lon, lat):  # map axes → pixels (the axes span the full width and the height below the header)
    x = (lon + 180) / 360 * W; y = 96 + (84 - lat) / 144 * (H - 96)
    return x, y


def render(lang, day, items, news, out, tmp):
    X = TX[lang]; d = dt.date.fromisoformat(day); dtxt = f"{d.day} {X['months'][d.month - 1]} {d.year}"
    rings = world_rings()
    fig, ax = base_map(X, dtxt, rings); base = to_img(fig)
    # every stop: a marker (pulse), then a card next to it
    stops = []
    for k, r in items:
        if not r: continue
        val = {'hot': lambda: fmt(lang, r['tmax']) + '°', 'cold': lambda: fmt(lang, r['tmin']) + '°', 'wet': lambda: f"{fmt(lang, r['pr'], False)} {X['mm']}",
               'snow': lambda: f"{fmt(lang, r['sn'], False)} {X['cm']}", 'wind': lambda: f"{fmt(lang, r['gu'], False)} {X['ms']}"}[k]()
        stops.append(dict(k=k, lat=r['lat'], lon=r['lon'], t1=X[k], t2=r[lang], big=val))
    for n in news:
        stops.append(dict(k='news', lat=n['lat'], lon=n['lon'], t1=n[lang + '_t'], t2=n[lang], big=''))
    import voice
    SAY = {'uz': dict(title='Dunyoda ob-havo. {d}.', hot='Eng issiq joy — {n}: {v}.', cold='Eng sovuq joy — {n}: {v}.', wet='Eng ko‘p yog‘in — {n}: {v}.',
                      snow='Eng ko‘p qor — {n}: {v}.', wind='Eng kuchli shamol — {n}: {v}.', end='Kundalik prognoz — Osmon kanalida va botida.'),
           'ru': dict(title='Погода в мире. {d}.', hot='Самое жаркое место — {n}: {v}.', cold='Самое холодное — {n}: {v}.', wet='Больше всего осадков — {n}: {v}.',
                      snow='Больше всего снега — {n}: {v}.', wind='Самый сильный ветер — {n}: {v}.', end='Ежедневный прогноз — в канале и боте Осмон.')}[lang]
    def said(sv):  # what the voice reads for a stop (units in words the voices know)
        v = sv['big'].replace('mm', 'millimetr' if lang == 'uz' else 'миллиметров').replace('мм', 'миллиметров').replace('sm qor', 'santimetr').replace('см снега', 'сантиметров')
        v = v.replace('m/s gacha', 'metr sekundiga').replace('м/с в порывах', 'метров в секунду').replace('−', '-').replace(',', '.' if lang == 'uz' else ',')
        return SAY[sv['k']].format(n=sv['t2'], v=v) if sv['k'] != 'news' else f"{sv['t1']}. {sv['t2']}"
    vo = voice.available(lang)
    v_title = voice.speak(lang, SAY['title'].format(d=dtxt)) if vo else None
    v_stops = [voice.speak(lang, said(sv)) for sv in stops] if vo else [None] * len(stops)
    v_end = voice.speak(lang, SAY['end']) if vo else None
    T_TITLE = max(2.4, (len(v_title) / voice.SR + 0.6) if v_title is not None else 0)
    D_STOP = [max(3.4, (len(c) / voice.SR + 0.9) if c is not None else 0) for c in v_stops]
    fr = tmp / f'w_{lang}'; fr.mkdir(); kf = 0
    def put(im):
        nonlocal kf; im.save(fr / f'{kf:05d}.jpg', quality=92); kf += 1
    # title
    tf = fig_new('#0a1f3d'); mark(tf, 0.5, 0.70, 150)
    tf.text(0.5, 0.50, X['title'], fontsize=86, fontweight='bold', color='white', ha='center', va='center')
    tf.text(0.5, 0.39, dtxt, fontsize=42, fontweight='bold', color=AMBER, ha='center', va='center'); title = to_img(tf)
    for i in range(int(T_TITLE * FPS)): put(title)
    for i in range(int(0.5 * FPS)): put(fade(title, base, i / (0.5 * FPS)))
    done = []  # stops already shown stay as small dots
    def frame(cur, ph):
        f2 = fig_new('#0a1f3d'); a2 = f2.add_axes([0, 0, 1, 1]); a2.axis('off')
        a2.set_xlim(0, W); a2.set_ylim(H, 0)
        a2.imshow(np.asarray(base), extent=[0, W, H, 0], zorder=0, aspect='auto')
        for s in done:
            x, y = project(s['lon'], s['lat']); a2.scatter([x], [y], s=110, color=COL[s['k']], ec='white', lw=1.5, zorder=3)
        x, y = project(cur['lon'], cur['lat']); c = COL[cur['k']]
        pr = (ph * 1.6) % 1
        a2.scatter([x], [y], s=200 + 2600 * pr, facecolor='none', ec=c, lw=3, alpha=1 - pr, zorder=4)
        a2.scatter([x], [y], s=260, color=c, ec='white', lw=2.5, zorder=5)
        e = min(1, ph / 0.35)
        if e > 0:
            bw, bh = (560, 190) if cur['big'] else (720, 250)
            bx = x + 40 if x < W - bw - 80 else x - 40 - bw; by = min(max(y - bh / 2, 120), H - bh - 40)
            a2.add_patch(FancyBboxPatch((bx, by), bw, bh, boxstyle='round,pad=0,rounding_size=22', fc=(0.03, 0.09, 0.2, 0.9 * e), ec=c, lw=2.5, zorder=6))
            a2.add_patch(FancyBboxPatch((bx, by), 14, bh, boxstyle='round,pad=0,rounding_size=7', fc=c, ec='none', alpha=e, zorder=7))
            a2.text(bx + 36, by + 44, cur['t1'], color=c, fontsize=22, fontweight='bold', va='center', alpha=e, zorder=8)
            if cur['big']:
                a2.text(bx + 36, by + 108, cur['big'], color='white', fontsize=46, fontweight='bold', va='center', alpha=e, zorder=8)
                a2.text(bx + 36, by + 160, cur['t2'], color='#c9d6e3', fontsize=20, va='center', alpha=e, zorder=8)
            else:
                import textwrap
                a2.text(bx + 36, by + 150, '\n'.join(textwrap.wrap(cur['t2'], 56)[:4]), color='white', fontsize=19, va='center', alpha=e, zorder=8, linespacing=1.3)
        return to_img(f2)
    last = base
    starts = [(0.3, v_title)]; tt = T_TITLE + 0.5
    for s, ds, vc in zip(stops, D_STOP, v_stops):
        n = int(ds * FPS); starts.append((tt + 0.25, vc)); tt += n / FPS
        for i in range(n): last = frame(s, i / n); put(last)
        done.append(s)
    # the end: all the dots, the sources, then the channel
    endf = frame(stops[-1], 0.99) if stops else base
    srcs = ', '.join(sorted({n['src'] for n in news})) or 'Open-Meteo'
    ef = fig_new('white'); mark(ef, 0.5, 0.66, 160, ink=NAVY, rings=(20, 32, 44))
    ef.text(0.5, 0.47, 'osmon', fontsize=72, fontweight='bold', color=NAVY, ha='center', va='center')
    ef.text(0.5, 0.37, X['more'], fontsize=30, color='#5b6876', ha='center', va='center')
    ef.text(0.5, 0.27, '@osmon_obhavo  ·  @ObHavo_ECMWF_bot', fontsize=30, fontweight='bold', color=NAVY, ha='center', va='center')
    ef.text(0.5, 0.08, X['src'].format(s=srcs), fontsize=15, color='#8a96a3', ha='center', va='center'); outro = to_img(ef)
    for i in range(int(0.6 * FPS)): put(fade(endf, outro, i / (0.6 * FPS)))
    starts.append((tt + 0.7, v_end))
    for i in range(int(max(3.0, (len(v_end) / voice.SR + 1.2) if v_end is not None else 0) * FPS)): put(outro)
    secs = kf / FPS
    import music
    music.write(tmp / f'm_{lang}.wav', voice.mix(music.make_calm(secs), [c for _, c in starts], [t for t, _ in starts]))
    part = out / f'.world_{lang}.part.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', str(fr / '%05d.jpg'), '-i', str(tmp / f'm_{lang}.wav'), '-map', '0:v', '-map', '1:a',
                    '-vf', 'format=yuv420p', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(part)], check=True)
    part.replace(out / f'world_{lang}.mp4'); shutil.rmtree(fr); print(out / f'world_{lang}.mp4', round(secs, 1), 's', flush=True)


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); day = sys.argv[2]
    langs = (sys.argv[3] if len(sys.argv) > 3 else 'uz,ru').split(',')
    fake = '--fake' in sys.argv
    if fake:
        items = [('hot', dict(uz='Marble Bar', ru='Марбл-Бар', lat=-21.17, lon=119.75, tmax=44.2)), ('cold', dict(uz='Oymyakon', ru='Оймякон', lat=63.46, lon=142.79, tmin=-48.6)),
                 ('wet', dict(uz='Vlora', ru='Влёра', lat=40.47, lon=19.49, pr=86.0)), ('snow', dict(uz='Alp tog‘lari', ru='Альпы', lat=46.5, lon=9.5, sn=32.0)),
                 ('wind', dict(uz='Farer orollari', ru='Фарерские острова', lat=62.0, lon=-6.8, gu=31.0))]
    else:
        R = fetch(points(), day); items = extremes(R)
    news = [n for n in json.load(open(ROOT / 'tools' / 'world_day_news.json')) if n.get('day') == day]
    tmp = pathlib.Path(tempfile.mkdtemp())
    for lang in langs: render(lang, day, items, news, out, tmp)
    json.dump({'day': day, 'items': [(k, r) for k, r in items], 'news': news}, open(out / 'world.json', 'w'), ensure_ascii=False, default=str)


if __name__ == '__main__':
    main()
