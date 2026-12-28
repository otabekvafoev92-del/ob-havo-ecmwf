"""OSMON Platform 5.0 · the editorial texts (UZ, RU) under one Uzbek video — only from the values the film used.
  python3 tools/platform/caption.py RUN.npz FILM.json → FILM.caption.json {uz, ru} (Telegram HTML, ≤ 1024 characters each)"""
import datetime as dt, json, math, pathlib, re, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from render import CENTRES
from motion_demo import RU as RUN_RU
TZ = dt.timedelta(hours=5)
WDU = ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']; WDR = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
MU = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']; MR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
NOTE_UZ = 'Material OSMON tomonidan ochiq meteorologik model ma’lumotlari asosida mustaqil tayyorlandi. Ishonchli ma’lumot uchun O‘zgidrometga murojaat qiling.'
NOTE_RU = 'Материал подготовлен OSMON на основе открытых данных численных метеорологических моделей. За достоверной информацией обращайтесь в Узгидромет.'
def sg(v): r = round(v); return ('−' if r < 0 else '+' if r > 0 else '') + f"{abs(r)}°"
def du(d): return f"{d.day}-{MU[d.month - 1]}, {WDU[d.weekday()]}"
def dr(d): return f"{d.day} {MR[d.month - 1]}, {WDR[d.weekday()]}"


def main():
    Z = np.load(sys.argv[1]); J = json.load(open(sys.argv[2])); kind = J['kind']; run = dt.datetime.fromisoformat(str(Z['run']).replace('Z', ''))
    steps = [int(s) for s in Z['steps']]; lat = Z['lat'].astype(float); lon = Z['lon'].astype(float); SI = {s: i for i, s in enumerate(steps)}
    def pt(A, lo_, la_): return float(A[np.argmin(np.abs(lat - la_)), np.argmin(np.abs(lon - lo_))])
    h0 = 6; win = [s for s in steps if h0 <= s <= h0 + 72]; first = run + dt.timedelta(hours=h0) + TZ; last = run + dt.timedelta(hours=h0 + 72) + TZ
    res = '0,1°' if str(Z['res']) == '0p1' else '0,25°'; src_uz = f"Model: ECMWF IFS {res}, hisob {run:%d.%m.%Y %H:%M} UTC"; src_ru = f"Модель: ECMWF IFS {res}, расчёт {run:%d.%m.%Y %H:%M} UTC"
    per_uz = f"{du(first)} {first:%H:%M} — {du(last)} {last:%H:%M}"; per_ru = f"{dr(first)} {first:%H:%M} — {dr(last)} {last:%H:%M}"
    U, R = [], []
    if kind == 'harorat':
        T2 = Z['2t'].astype(np.float32); T2 = T2 - 273.15 if np.nanmean(T2) > 150 else T2
        vals = {nm: [pt(T2[SI[s]], lo_, la_) for s in win] for nm, lo_, la_ in CENTRES}
        mx = max(vals.items(), key=lambda kv: max(kv[1])); mn = min(vals.items(), key=lambda kv: min(kv[1]))
        tk = vals['Toshkent']; days = {}
        for s, v in zip(win, tk): d = (run + dt.timedelta(hours=s) + TZ).date(); days.setdefault(d, []).append(v)
        U += ['🌡 <b>O‘zbekistonda havo harorati · 72 soat</b>', per_uz, '']; R += ['🌡 <b>Температура воздуха в Узбекистане · 72 часа</b>', per_ru, '']
        U.append(f"<blockquote>Eng iliq: {mx[0]} — {sg(max(mx[1]))}. Eng sovuq: {mn[0]} — {sg(min(mn[1]))}.</blockquote>")
        R.append(f"<blockquote>Теплее всего: {RUN_RU[mx[0]]} — {sg(max(mx[1]))}. Холоднее всего: {RUN_RU[mn[0]]} — {sg(min(mn[1]))}.</blockquote>")
        U.append('<b>Toshkent</b> (3 soatlik model qiymatlari, eng yuqori / eng past):'); R.append('<b>Ташкент</b> (3-часовые значения модели, макс. / мин.):')
        for d, v in days.items():
            if len(v) >= 4: U.append(f"• {d.day}-{MU[d.month - 1]}, {WDU[d.weekday()]}: {sg(max(v))} / {sg(min(v))}"); R.append(f"• {d.day} {MR[d.month - 1]}, {WDR[d.weekday()]}: {sg(max(v))} / {sg(min(v))}")
    if kind == 'yogin':
        tp = Z['tp'].astype(np.float32) * 1000; tot = {nm: pt(tp[SI[win[-1]]] - tp[SI[win[0]]], lo_, la_) for nm, lo_, la_ in CENTRES}
        sf = Z['sf'].astype(np.float32) * 1000 if 'sf' in Z.files and np.isfinite(Z['sf']).any() else None
        wet = sorted([kv for kv in tot.items() if kv[1] >= 0.5], key=lambda kv: -kv[1])
        U += ['🌧 <b>O‘zbekistonda yog‘in va bulutlilik · 72 soat</b>', per_uz, '']; R += ['🌧 <b>Осадки и облачность в Узбекистане · 72 часа</b>', per_ru, '']
        if wet:
            snow = {nm: (pt(sf[SI[win[-1]]] - sf[SI[win[0]]], lo_, la_) if sf is not None else 0) for nm, lo_, la_ in CENTRES}
            ph_u = lambda nm: 'qor' if snow[nm] >= 0.7 * tot[nm] else 'qor va yomg‘ir' if snow[nm] >= 0.3 * tot[nm] else 'yomg‘ir'
            ph_r = lambda nm: 'снег' if snow[nm] >= 0.7 * tot[nm] else 'снег с дождём' if snow[nm] >= 0.3 * tot[nm] else 'дождь'
            U.append('<blockquote>' + '; '.join(f"{nm}: {ph_u(nm)}, {tot[nm]:.1f} mm".replace('.', ',') for nm, _ in wet[:5]) + '</blockquote>')
            R.append('<blockquote>' + '; '.join(f"{RUN_RU[nm]}: {ph_r(nm)}, {tot[nm]:.1f} мм".replace('.', ',') for nm, _ in wet[:5]) + '</blockquote>')
            U.append('Yog‘in turi — modelning qor ulushi bo‘yicha.'); R.append('Тип осадков — по доле снега в модели.')
        else:
            U.append('<blockquote>72 soat davomida viloyat markazlarida sezilarli yog‘in kutilmaydi (0,5 mm dan kam).</blockquote>'); R.append('<blockquote>В ближайшие 72 часа в областных центрах существенных осадков не ожидается (меньше 0,5 мм).</blockquote>')
    if kind == 'shamol':
        u, v = Z['10u'].astype(np.float32), Z['10v'].astype(np.float32); g = Z['10fg'].astype(np.float32) if '10fg' in Z.files and np.isfinite(Z['10fg']).any() else None
        sp = {nm: max(math.hypot(pt(u[SI[s]], lo_, la_), pt(v[SI[s]], lo_, la_)) for s in win) for nm, lo_, la_ in CENTRES}
        top = sorted(sp.items(), key=lambda kv: -kv[1])[:4]
        U += ['💨 <b>O‘zbekistonda yer sathidagi shamol · 72 soat</b>', per_uz, '']; R += ['💨 <b>Приземный ветер в Узбекистане · 72 часа</b>', per_ru, '']
        U.append('<blockquote>Eng kuchli o‘rtacha shamol: ' + ', '.join(f"{nm} — {x:.0f} m/s" for nm, x in top) + '</blockquote>'); R.append('<blockquote>Самый сильный средний ветер: ' + ', '.join(f"{RUN_RU[nm]} — {x:.0f} м/с" for nm, x in top) + '</blockquote>')
        if g is not None:
            gm = {nm: max(pt(g[SI[s]], lo_, la_) for s in win) for nm, lo_, la_ in CENTRES}; gt = max(gm.items(), key=lambda kv: kv[1])
            U.append(f"Shamol zarbi {gt[1]:.0f} m/s gacha ({gt[0]})."); R.append(f"Порывы до {gt[1]:.0f} м/с ({RUN_RU[gt[0]]}).")
    U += ['', src_uz, f"<i>{NOTE_UZ}</i>", '', '📣 @osmon_obhavo']; R += ['', src_ru, f"<i>{NOTE_RU}</i>", '', '📣 @osmon_obhavo']
    out = dict(uz='\n'.join(U), ru='\n'.join(R)); L = {k: len(re.sub('<[^>]+>', '', v)) for k, v in out.items()}; out['length'] = L
    json.dump(out, open(pathlib.Path(sys.argv[2]).with_suffix('.caption.json'), 'w'), ensure_ascii=False, indent=1); print(out['uz']); print(out['ru']); print(L)


if __name__ == '__main__':
    main()
