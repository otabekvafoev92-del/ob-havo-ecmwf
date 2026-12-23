"""Osmon «Туман и видимость» — the analysis under the film (ru, uz): where, when (forms · peak · clears), how far one sees, and why (the weather).

Everything comes from the same field the film shows. A calculated visibility is called an estimate of the fog risk (never «the visibility»).
The channel's caption: both languages as quotes + the information block (collapsed) + the footer, within Telegram's 1024 characters
(the zones are cut, never the block). No fog: a short text alone (the channel gets no empty film).
"""
import datetime as dt, html
import numpy as np

CAP = 1024
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'
INFO = {'uz': 'ℹ️ Manba: {src}. Osmon ob havo — mustaqil axborot loyihasi. Ushbu ma’lumotlar O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy prognoz va ogohlantirishlar uchun O‘zgidrometga murojaat qiling.',
        'ru': 'ℹ️ Источник: {src}. Osmon ob havo — независимый информационный проект. Представленные данные не являются официальным прогнозом Узгидромета. За официальными прогнозами и предупреждениями обращайтесь в Узгидромет.'}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
VCLS = {'uz': ['50 m dan kam', '50–199 m', '200–499 m', '500–999 m'], 'ru': ['менее 50 м', '50–199 м', '200–499 м', '500–999 м']}
e = html.escape


def tg_len(h):
    import re
    return len(html.unescape(re.sub(r'<[^>]+>', '', h)).encode('utf-16-le')) // 2


def vcls(v): return 0 if v < 50 else 1 if v < 200 else 2 if v < 500 else 3


def build(G, Z, V, npz, meta, start, demo):
    clock = lambda h: start + dt.timedelta(hours=h)
    hh = lambda h: f"{clock(h):%H:%M}"
    day = lambda d, L: f"{d.day} {MON[L][d.month - 1]}" if L == 'ru' else f"{d.day}-{MON[L][d.month - 1]}"
    slot = 'am' if start.hour < 14 else 'pm'
    est = not meta.get('direct', False)
    rl = dt.datetime.fromisoformat(meta['run_local']) if meta.get('run_local') else None
    src = {'ru': f"ECMWF Open Data, IFS 0,1° (прогон {rl.day} {MON['ru'][rl.month - 1]} {rl:%H:%M} по Ташкенту)" + ('; видимость — расчётная оценка риска тумана по температуре, точке росы и ветру' if est else '') if rl else 'демонстрационные данные',
           'uz': f"ECMWF Open Data, IFS 0,1° ({rl.day}-{MON['uz'][rl.month - 1]} {rl:%H:%M}, Toshkent vaqti hisobi)" + ('; ko‘rinish — harorat, shudring nuqtasi va shamol bo‘yicha tuman xavfining hisoblangan bahosi' if est else '') if rl else 'namoyish ma’lumotlari'}
    head = {'ru': ('🌫 Туман и видимость · ' + ('утро и день' if slot == 'am' else 'ночь и утро') + f", {day(start.date(), 'ru')}"),
            'uz': ('🌫 Tuman va ko‘rinish · ' + ('ertalab va kunduzi' if slot == 'am' else 'tun va ertalab') + f", {day(start.date(), 'uz')}")}
    RH, W = (npz['RH'], npz['W']) if npz is not None and npz['RH'].ndim == 3 else (None, None)
    zl = {'ru': [], 'uz': []}; zs = {'ru': [], 'uz': []}   # full lines (the bot) and short ones (the channel's two-language caption)
    import re
    short = lambda t: re.sub(r' (viloyati|tumani|shahri|район|область|обл\.|районы)$', '', t)
    for z in Z:
        reg = {L: ', '.join(G.regions[r]['name'][L] for r in z['regions'][:2]) for L in ('ru', 'uz')}
        ds = {L: [G.districts[i]['name'][L] for i in z['districts']] for L in ('ru', 'uz')}
        dtx = {L: ', '.join(ds[L][:3]) + ((f" и ещё {len(ds[L]) - 3}" if L == 'ru' else f" va yana {len(ds[L]) - 3}") if len(ds[L]) > 3 else '') for L in ds}
        vc = vcls(z['vmin']); f, p0, p1, d = hh(z['form']), hh(z['peak'][0]), hh(z['peak'][1]), hh(z['diss'])
        fr = {'ru': f"уже с {f}" if z.get('already') else f"с {f}", 'uz': f"{f} dan (boshidanoq)" if z.get('already') else f"{f} dan"}
        to = {'ru': f"и сохраняется после {d}" if z.get('persists') else f"до {d}", 'uz': f"va {d} dan keyin ham saqlanadi" if z.get('persists') else f"{d} gacha"}
        zl['ru'].append(f"• {reg['ru']}: {dtx['ru']}. {fr['ru'][0].upper() + fr['ru'][1:]} {to['ru']}, сильнее всего {p0}–{p1}; видимость {'(оценка) ' if est else ''}местами {VCLS['ru'][vc]}.")
        zl['uz'].append(f"• {reg['uz']}: {dtx['uz']}. {fr['uz']} {to['uz']}, eng kuchli {p0}–{p1}; ko‘rinish {'(baho) ' if est else ''}ayrim joylarda {VCLS['uz'][vc]}.")
        for L in ('ru', 'uz'):
            rs = ', '.join(short(G.regions[r]['name'][L]) for r in z['regions'][:2]); dd = ', '.join(short(x) for x in ds[L][:2])
            more = (f" +{len(ds[L]) - 2}" if len(ds[L]) > 2 else '')
            span = (('весь период' if L == 'ru' else 'butun davr') if z.get('already') and z.get('persists') else
                    (f"до {d}" if L == 'ru' else f"{d} gacha") if z.get('already') else (f"с {f}" if L == 'ru' else f"{f} dan") if z.get('persists') else f"{f}–{d}")
            zs[L].append(f"• {rs} ({dd}{more}): {span}, " + (f"пик {p0}–{p1}, видимость ≈ {VCLS['ru'][vc]}." if L == 'ru' else f"eng kuchli {p0}–{p1}, ko‘rinish ≈ {VCLS['uz'][vc]}."))
    # the weather behind it: the wind and the humidity in the fog at its peak
    why = {'ru': '', 'uz': ''}
    if Z and RH is not None:
        ws, rh = [], []
        for z in Z:
            h = int(round((z['peak'][0] + z['peak'][1]) / 2)); m = V[h] < 1000
            if m.any(): ws.append(float(np.median(W[h][m]))); rh.append(float(np.median(RH[h][m])))
        if ws:
            w, r = round(max(ws)), round(min(rh))
            why['ru'] = f"Причина: {'ночное выхолаживание, ' if slot == 'pm' else ''}слабый ветер (около {max(1, w)} м/с) и влажный воздух у земли (≈{r} %), в низинах и долинах туман держится до потепления."
            why['uz'] = f"Sababi: {'tungi sovish, ' if slot == 'pm' else ''}kuchsiz shamol (taxminan {max(1, w)} m/s) va yer yuzasidagi nam havo (≈{r} %); pastliklar va vodiylarda tuman havo isiguncha saqlanadi."
    none = {'ru': 'Туман по Узбекистану в ближайшие 24 часа не прогнозируется: видимость везде более 1 км.',
            'uz': 'Yaqin 24 soatda O‘zbekiston bo‘ylab tuman kutilmaydi: ko‘rinish hamma joyda 1 km dan ortiq.'}
    period = {L: f"{hh(0)} {day(clock(0).date(), L)} – {hh(24)} {day(clock(24).date(), L)}" for L in ('ru', 'uz')}

    def text(L, nz, compact=False):
        src_l = zs[L] if compact else zl[L]
        lines = src_l[:nz] if Z else [none[L]]
        if Z and len(zl[L]) > nz: lines.append(f"… и ещё зон: {len(zl[L]) - nz}" if L == 'ru' else f"… yana {len(zl[L]) - nz} ta hudud")
        if why[L] and nz >= 2 and not compact: lines.append(why[L])
        return '\n'.join(lines)

    def one(L, nz=5):
        return f"<b>{e(head[L])}</b>\n🕒 {e(period[L])}\n<blockquote>{e(text(L, nz))}</blockquote>\n<blockquote expandable>{e(INFO[L].format(src=src[L]))}</blockquote>\n{FOOT}"

    srs = {'ru': f"ECMWF IFS 0,1°, прогон {rl.day} {MON['ru'][rl.month - 1]} {rl:%H:%M}" + ('; видимость — расчётная оценка' if est else '') if rl else 'демо',
           'uz': f"ECMWF IFS 0,1°, {rl.day}-{MON['uz'][rl.month - 1]} {rl:%H:%M} hisobi" + ('; ko‘rinish — hisoblangan baho' if est else '') if rl else 'demo'}

    def both(nz):   # the channel: both languages, short lines; the information block word for word, with the short source
        parts = [f"<b>{e(head[L])}</b>\n<blockquote>{e(text(L, nz, True))}</blockquote>" for L in ('uz', 'ru')]
        return '\n\n'.join(parts) + '\n\n<blockquote expandable>' + '\n\n'.join(e(INFO[L].format(src=srs[L])) for L in ('uz', 'ru')) + '</blockquote>\n' + FOOT

    cap = None
    for nz in (5, 4, 3, 2, 1):
        cap = both(nz)
        if tg_len(cap) <= CAP: break
    co = {}
    for L in ('ru', 'uz'):
        for nz in (5, 4, 3, 2, 1):
            co[L] = one(L, nz)
            if tg_len(co[L]) <= CAP: break
    return dict(caption=cap, caption_len=tg_len(cap), caption_one=co, comment={L: dict(head=head[L], text=text(L, 5)) for L in ('ru', 'uz')},
                zones=[dict(regions=[G.regions[r]['name']['ru'] for r in z['regions'][:3]], vmin=round(z['vmin']), form=hh(z['form']), peak=[hh(z['peak'][0]), hh(z['peak'][1])],
                            diss=hh(z['diss']), area=z['area']) for z in Z])
