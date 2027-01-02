"""OSMON · Ertangi harorat — the daily voiced temperature film (the owner, 02.01.2027: «ежедневный прогноз по температуре с голосом»).

Tomorrow in Tashkent time, 02:00 → 23:00, the model's own 3-hour steps (ECMWF IFS 0.1°, 2 m temperature), drawn by the approved film
engine (tools/radar/render.py, period «1d»: compass, stepped classes, the 14 centres, Tashkent chart). The Uzbek narration (ElevenLabs
Akmal, the Edge voice as fallback) is written only from the same model values and timed to the picture: the night/morning sentence while
the map shows 02–08, the day sentence while it shows 11–17, the change against today while it shows 20–23. Texts under the film: UZ and RU.

  python3 tools/daily/temp_day.py FIELDS.npz OUT_DIR     (ELEVENLABS_API_KEY, OSMON_VOICE=eleven for the library voice)
Outputs: OUT_DIR/temp_day_uz.mp4, OUT_DIR/temp_day.json (facts, narration with times, captions uz / ru)."""
import datetime as dt, json, os, pathlib, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; R = HERE.parent
sys.path[:0] = [str(R / 'live3d'), str(R / 'radar')]
import live_now as LN   # son_uz, speak (ElevenLabs → Edge)

TZ = dt.timedelta(hours=5)
WDU = ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']
WDR = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
MR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
# the 14 administrative centres (as on the map) — the voice names them in Uzbek
C = [('Toshkent', 'Ташкент', 69.2401, 41.2995), ('Nurafshon', 'Нурафшан', 69.35, 41.045), ('Guliston', 'Гулистан', 68.7842, 40.4897),
     ('Jizzax', 'Джизак', 67.8422, 40.1158), ('Samarqand', 'Самарканд', 66.9597, 39.6542), ('Farg‘ona', 'Фергана', 71.7864, 40.3864),
     ('Namangan', 'Наманган', 71.6726, 40.9983), ('Andijon', 'Андижан', 72.3442, 40.7821), ('Qarshi', 'Карши', 65.79, 38.8606),
     ('Termiz', 'Термез', 67.2783, 37.2242), ('Buxoro', 'Бухара', 64.4231, 39.7747), ('Navoiy', 'Навои', 65.3792, 40.1039),
     ('Urganch', 'Ургенч', 60.6333, 41.55), ('Nukus', 'Нукус', 59.6103, 42.4531)]
LOC_UZ = {'Toshkent': 'Toshkentda', 'Farg‘ona': 'Farg‘onada', 'Samarqand': 'Samarqandda'}


def loc(n): return LOC_UZ.get(n, n + 'da')
def sg(t): r = int(round(t)); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}°'
def tv(t):
    r = int(round(t)); return 'nol daraja' if r == 0 else f"{LN.son_uz(r)} daraja {'sovuq' if r < 0 else 'iliq'}"
def tr(a, b):
    """a range «-5…-2» for the voice: «besh darajadan ikki darajagacha sovuq»"""
    a, b = int(round(a)), int(round(b))
    if a == b: return tv(a)
    if a < 0 and b < 0: return f"{LN.son_uz(-b)} darajadan {LN.son_uz(-a)} darajagacha sovuq"
    if a > 0 and b > 0: return f"{LN.son_uz(a)} darajadan {LN.son_uz(b)} darajagacha iliq"
    return f"{tv(a)}dan {tv(b)}gacha"


def main():
    npz, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    Z = np.load(npz); run = dt.datetime.fromisoformat(str(Z['run']).replace('Z', '')); steps = [int(s) for s in Z['steps']]
    lat, lon = Z['lat'].astype(float), Z['lon'].astype(float); T2 = Z['2t'].astype(np.float32); T2 = T2 - 273.15 if np.nanmean(T2) > 150 else T2
    now_l = dt.datetime.utcnow() + TZ; day = (now_l + dt.timedelta(days=1)).date()
    t_from = dt.datetime.combine(day, dt.time(2)) - TZ                       # tomorrow 02:00 Tashkent, in UTC
    want = [t_from + dt.timedelta(hours=3 * i) for i in range(8)]            # 02, 05 … 23 Tashkent
    have = {run + dt.timedelta(hours=s): i for i, s in enumerate(steps)}
    miss = [t for t in want if t not in have]
    if miss: raise SystemExit(f'the run {run:%Y-%m-%d %H} UTC does not cover tomorrow: missing {[f"{t:%H}" for t in miss]} UTC')
    ij = lambda lo_, la_: (int(np.abs(lat - la_).argmin()), int(np.abs(lon - lo_).argmin()))
    V = {n: [float(T2[have[t]][ij(lo_, la_)]) for t in want] for n, _, lo_, la_ in C}
    night = {n: min(v[:3]) for n, v in V.items()}; dayx = {n: max(v[3:6]) for n, v in V.items()}
    # today's daytime maximum at the same places (11–17 Tashkent) — only when the run covers it (the change sentence is left out otherwise)
    today = [dt.datetime.combine(day - dt.timedelta(days=1), dt.time(h)) - TZ for h in (11, 14, 17)]
    prev = {n: max(float(T2[have[t]][ij(lo_, la_)]) for t in today) for n, _, lo_, la_ in C} if all(t in have for t in today) else None
    cold = min(night, key=night.get); warm = max(dayx, key=dayx.get)
    vall = [dayx[n] for n in ('Farg‘ona', 'Namangan', 'Andijon')]
    wd, dd = WDU[day.weekday()], f"{day.day}-{MU[day.month - 1]}"
    # the narration: four lines, each heard while its part of the day is on the map
    L1 = f"Ertaga, {dd}, {wd} kuni O‘zbekistonda havo harorati."
    L2 = (f"Tunda va ertalab eng sovuq joy {cold} — {tv(night[cold])}. Toshkentda ertalab {tv(night['Toshkent'])}, "
          f"Samarqandda {tv(night['Samarqand'])}.")
    L3 = (f"Kunduzi eng iliq {loc(warm)} — {tv(dayx[warm])}. Toshkentda kunduzi {tv(dayx['Toshkent'])}, "
          f"Farg‘ona vodiysida {tr(min(vall), max(vall))}, Nukusda {tv(dayx['Nukus'])}.")
    if prev is not None:
        d_ = dayx['Toshkent'] - prev['Toshkent']; k_ = int(round(abs(d_)))
        L4 = ("Kunduzgi harorat Toshkentda bugungidan deyarli farq qilmaydi." if k_ < 2 else
              f"Toshkentda kunduzgi harorat bugungidan {LN.son_uz(k_)} daraja {'yuqori' if d_ > 0 else 'past'} bo‘ladi.")
    else: L4 = f"Kechqurun Toshkentda {tv(V['Toshkent'][6])}."
    LINES = [L1, L2, L3, L4]
    os.environ.setdefault('OSMON_VOICE', 'eleven')
    DUR = LN.speak(LINES, out / 'vo')
    if not DUR or not all(DUR): raise SystemExit('the voice failed')
    # one hold for every step (the engine's true 3-hour step) long enough for each line inside its part of the day
    hold = max(2.2, (0.3 + DUR[0] + 0.35 + DUR[1] + 0.5) / 3, (DUR[2] + 0.9) / 3, (DUR[3] + 0.9 - 1.0) / 2)
    fps_s = int(round(hold * 30)); hold = fps_s / 30
    T0 = [0.3, 0.3 + DUR[0] + 0.35, 3 * hold + 0.35, 6 * hold + 0.35]
    NAR = [dict(t=round(t, 2), text=x, d=round(d, 2)) for t, x, d in zip(T0, LINES, DUR)]
    for a, b in zip(NAR, NAR[1:]): assert b['t'] >= a['t'] + a['d'] + 0.2, 'voice overlap'
    env = dict(os.environ, OSMON_FROM=t_from.strftime('%Y-%m-%dT%H:%MZ'), OSMON_HOLD=f'{hold:.4f}')
    subprocess.run([sys.executable, '-u', str(R / 'radar' / 'render.py'), npz, str(out / 'film'), '--workers', '4', '--langs', 'uz', '--layers', 'temp', '--periods', '1d'], check=True, env=env)
    film = out / 'film' / 'uz' / 'temp_1d_uz.mp4'
    # the voice over the film's own quiet sound (ducked), loudness for phones
    ins, flt = [], []
    for i, n_ in enumerate(NAR):
        ins += ['-i', str(out / 'vo' / f'{i}.mp3')]; ms = int(n_['t'] * 1000); flt.append(f'[{i + 1}:a]aresample=48000,highpass=f=70,adelay={ms}|{ms}[v{i}]')
    fc = ';'.join(flt) + ';' + ''.join(f'[v{i}]' for i in range(len(NAR))) + f'amix=inputs={len(NAR)}:normalize=0[vo];[0:a]volume=0.18[bg];[bg][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000[a]'
    fin = out / 'temp_day_uz.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(film), *ins, '-filter_complex', fc, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', str(fin)], check=True)
    # the texts under the film (uz / ru) from the same values
    rows_uz = '\n'.join(f"• {n}: kechasi {sg(night[n])}, kunduzi {sg(dayx[n])}" for n, *_ in C)
    rows_ru = '\n'.join(f"• {r}: ночью {sg(night[n])}, днём {sg(dayx[n])}" for n, r, *_ in C)
    src_uz = f"Model: ECMWF IFS 0,1°, hisob {run:%d.%m.%Y %H:%M} UTC"; src_ru = f"Модель: ECMWF IFS 0,1°, расчёт {run:%d.%m.%Y %H:%M} UTC"
    cuz = (f"🌡 <b>Ertangi harorat · {dd}, {wd}</b>\n\n<blockquote>Eng sovuq: {cold} — {sg(night[cold])} (tunda). Eng iliq: {warm} — {sg(dayx[warm])} (kunduzi). "
           f"Toshkent: {sg(night['Toshkent'])} … {sg(dayx['Toshkent'])}.</blockquote>\n\n{rows_uz}\n\n<i>{src_uz}. OSMON — ochiq model ma’lumotlari asosidagi mustaqil tahlil.</i>\n"
           f"<i>Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.</i>\n\n📲 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot")
    cru = (f"🌡 <b>Температура на завтра · {day.day} {MR[day.month - 1]}, {WDR[day.weekday()]}</b>\n\n<blockquote>Холоднее всего: {dict((a, b) for a, b, *_ in C)[cold]} — {sg(night[cold])} (ночью). "
           f"Теплее всего: {dict((a, b) for a, b, *_ in C)[warm]} — {sg(dayx[warm])} (днём). Ташкент: {sg(night['Toshkent'])} … {sg(dayx['Toshkent'])}.</blockquote>\n\n{rows_ru}\n\n"
           f"<i>{src_ru}. OSMON — самостоятельный анализ открытых данных моделей.</i>\n<i>За достоверной информацией обращайтесь в Узгидромет.</i>\n\n📲 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot")
    json.dump(dict(day=str(day), run=f'{run:%Y-%m-%dT%H:%MZ}', window_utc=[f'{t:%Y-%m-%dT%H:%MZ}' for t in want], hold=hold, night=night, day_max=dayx,
                   today_max=prev, narration=NAR, captions=dict(uz=cuz, ru=cru)), open(out / 'temp_day.json', 'w'), ensure_ascii=False, indent=1)
    print(cuz); print(cru); print(json.dumps(NAR, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
