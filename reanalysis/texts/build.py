"""Captions and conclusions in ru / uz / en from one result dictionary. The conclusion states what the numbers say and nothing else: no «record» without a full official series, no cause."""
import datetime as dt
from reanalysis.config import settings as S
from reanalysis.texts.dictionary import G, MONTH, MONTH_NOM_RU, DISCLAIMER, SYNTH, g
from reanalysis.statistics.month import classify_t, classify_p


def num(v, l, d=1, sign=False):
    if v is None: return '—'
    r = round(v, d); s = f'{abs(r):.{d}f}'; s = s.replace('.', ',') if l in ('ru', 'uz') else s
    return (('+' if r > 0 else '−' if r < 0 else '') if sign else ('−' if r < 0 else '')) + s


def fdate(iso, l):
    d = dt.date.fromisoformat(iso); return f"{d.day} {MONTH['ru'][d.month - 1]}" if l == 'ru' else f"{d.day}-{MONTH['uz'][d.month - 1].lower()}" if l == 'uz' else f"{d.day} {MONTH['en'][d.month - 1]}"


def month_label(y, m, l, genitive=False): return MONTH['ru'][m - 1] if (l == 'ru' and genitive) else (MONTH_NOM_RU[m - 1] if l == 'ru' else MONTH[l][m - 1])


def title(res, l):
    y, m = res['period']['year'], res['period']['month']; name = res['territory']['name'][l]
    if l == 'ru': return f"Климатические итоги {MONTH['ru'][m - 1]} — {name}"
    if l == 'uz': return f"{MONTH['uz'][m - 1]} iqlim yakunlari — {name}"
    return f"Climate summary of {MONTH['en'][m - 1]} — {name}"


def conclusion(res, l):
    st = res['stats']; mon = month_label(res['period']['year'], res['period']['month'], l); tc = classify_t(st.get('t_anom')); pc = classify_p(st.get('p_pct'), st.get('p_dev'))
    reg = res.get('regions') or []; top = None
    if reg and tc in ('warm', 'cold'):
        cand = [r for r in reg if r.get('t_anom') is not None]; top = max(cand, key=lambda r: r['t_anom']) if tc == 'warm' else min(cand, key=lambda r: r['t_anom']) if cand else None
    a = num(abs(st['t_anom']), l) if st.get('t_anom') is not None else None
    out = []
    if l == 'ru':
        if tc == 'warm': out.append(f"{mon.capitalize()} оказался теплее климатической нормы: в среднем по территории на {a} °C.")
        elif tc == 'cold': out.append(f"{mon.capitalize()} оказался холоднее климатической нормы: в среднем по территории на {a} °C.")
        elif tc == 'near': out.append(f"Температура в {mon[:-1] + 'е' if mon.endswith(('ь', 'й')) else mon + 'е'} была близка к климатической норме.")
        if top and len(reg) > 1: out.append(f"Наиболее заметное отклонение — {top['name'][l]} ({num(top['t_anom'], l, 1, True)} °C).")
        if pc == 'more': out.append(f"Осадков выпало больше нормы{(' — ' + num(st['p_pct'], l, 0) + '% нормы') if st.get('p_pct') is not None else (', на ' + num(st['p_dev'], l, 0) + ' мм больше')}.")
        elif pc == 'less': out.append(f"Осадков выпало меньше нормы{(' — ' + num(st['p_pct'], l, 0) + '% нормы') if st.get('p_pct') is not None else (', на ' + num(abs(st['p_dev']), l, 0) + ' мм меньше')}.")
        elif pc == 'near': out.append("Сумма осадков была близка к норме.")
    elif l == 'uz':
        if tc == 'warm': out.append(f"{mon} iqlim me’yoridan iliqroq bo‘ldi: hudud bo‘yicha o‘rtacha {a} °C ga.")
        elif tc == 'cold': out.append(f"{mon} iqlim me’yoridan sovuqroq bo‘ldi: hudud bo‘yicha o‘rtacha {a} °C ga.")
        elif tc == 'near': out.append(f"{mon}dagi harorat iqlim me’yoriga yaqin bo‘ldi.")
        if top and len(reg) > 1: out.append(f"Eng sezilarli farq — {top['name'][l]} ({num(top['t_anom'], l, 1, True)} °C).")
        if pc == 'more': out.append(f"Yog‘in me’yordan ko‘p bo‘ldi{(' — me’yorning ' + num(st['p_pct'], l, 0) + '%') if st.get('p_pct') is not None else (', ' + num(st['p_dev'], l, 0) + ' mm ko‘p')}.")
        elif pc == 'less': out.append(f"Yog‘in me’yordan kam bo‘ldi{(' — me’yorning ' + num(st['p_pct'], l, 0) + '%') if st.get('p_pct') is not None else (', ' + num(abs(st['p_dev']), l, 0) + ' mm kam')}.")
        elif pc == 'near': out.append("Yog‘in miqdori me’yorga yaqin bo‘ldi.")
    else:
        if tc == 'warm': out.append(f"{mon} was warmer than the climatological normal: {a} °C above it on average over the territory.")
        elif tc == 'cold': out.append(f"{mon} was colder than the climatological normal: {a} °C below it on average over the territory.")
        elif tc == 'near': out.append(f"Temperature in {mon} was close to the climatological normal.")
        if top and len(reg) > 1: out.append(f"The most noticeable deviation was in {top['name'][l]} ({num(top['t_anom'], l, 1, True)} °C).")
        if pc == 'more': out.append(f"Precipitation was above normal{(' — ' + num(st['p_pct'], l, 0) + '% of normal') if st.get('p_pct') is not None else (', ' + num(st['p_dev'], l, 0) + ' mm more')}.")
        elif pc == 'less': out.append(f"Precipitation was below normal{(' — ' + num(st['p_pct'], l, 0) + '% of normal') if st.get('p_pct') is not None else (', ' + num(abs(st['p_dev']), l, 0) + ' mm less')}.")
        elif pc == 'near': out.append("Precipitation was close to normal.")
    return ' '.join(out)


def quote(s): return f'<blockquote>{s}</blockquote>'


def caption(res, l, updated_txt=''):
    """Returns (short, full): short fits a photo caption (1024), full is the whole post."""
    st = res['stats']; P = res['period']; reg = res.get('regions') or []; mm = g('mm', l)
    from html import escape as esc
    pct = f" ({num(st['p_pct'], l, 0)}% {'нормы' if l == 'ru' else 'me’yor' if l == 'uz' else 'of normal'})" if st.get('p_pct') is not None else ''
    dev = '' if st.get('p_pct') is not None or st.get('p_dev') is None else f" ({num(st['p_dev'], l, 0, True)} {mm} {'к норме' if l == 'ru' else 'me’yorga nisbatan' if l == 'uz' else 'vs normal'})"
    top = max([r for r in reg if r.get('t_anom') is not None], key=lambda r: abs(r['t_anom']), default=None)
    head = f"📊 <b>{esc(title(res, l))}</b>"
    c = conclusion(res, l)
    lines = [f"🌡 {g('tmean', l)}: {num(st.get('t_mean'), l)} °C", f"📈 {g('anomaly', l)}: {num(st.get('t_anom'), l, 1, True)} °C"]
    if st.get('warmest'): lines += [f"🔥 {g('warmest', l)}: {fdate(st['warmest']['date'], l)}", f"❄️ {g('coldest', l)}: {fdate(st['coldest']['date'], l)}"]
    lines.append(f"🌧 {g('precip_acc', l)}: {num(st.get('p_total'), l, 0)} {mm}{pct}{dev}")
    if top and len(reg) > 1: lines.append(f"📍 {g('maxdev', l)}: {esc(top['name'][l])} ({num(top['t_anom'], l, 1, True)} °C)")
    # by region: where it was warmest / least warm against the normal, the wettest and the driest, how many regions were above the normal
    rb = []
    rt = [r for r in reg if r.get('t_anom') is not None]; rp = [r for r in reg if r.get('p_pct') is not None]
    if len(reg) > 1 and rt:
        W = {'ru': ('По областям', 'теплее нормы', 'из', 'сильнее всего', 'слабее всего', 'больше всего осадков', 'меньше всего', 'выше нормы по осадкам'),
             'uz': ('Viloyatlar bo‘yicha', 'me’yordan iliq', 'tadan', 'eng ko‘p', 'eng kam', 'eng ko‘p yog‘in', 'eng kam', 'yog‘in me’yordan ko‘p'),
             'en': ('By region', 'warmer than normal', 'of', 'most', 'least', 'wettest', 'driest', 'above the precipitation normal')}[l]
        nm = lambda r: esc(r['name'][l].replace(' viloyati', '').replace(' обл.', '').replace(' Region', ''))
        hi = max(rt, key=lambda r: r['t_anom']); lo = min(rt, key=lambda r: r['t_anom']); nw = sum(r['t_anom'] > 0 for r in rt)
        cnt = (f"{len(rt)} {W[2]} {nw}" if l == 'uz' else f"{nw} {W[2]} {len(rt)}")
        rb.append(f"🌡 {W[1]}: {cnt} · {W[3]} {nm(hi)} ({num(hi['t_anom'], l, 1, True)} °C), {W[4]} {nm(lo)} ({num(lo['t_anom'], l, 1, True)} °C)")
        if rp:
            we = max(rp, key=lambda r: r['p_pct']); dr = min(rp, key=lambda r: r['p_pct']); nwet = sum(r['p_pct'] > 100 for r in rp)
            cp = (f"{len(rp)} {W[2]} {nwet}" if l == 'uz' else f"{nwet} {W[2]} {len(rp)}")
            rb.append(f"🌧 {W[7]}: {cp} · {W[5]}: {nm(we)} ({num(we['p_pct'], l, 0)}%), {W[6]}: {nm(dr)} ({num(dr['p_pct'], l, 0)}%)")
        rb.insert(0, f"🗺 <b>{W[0]}</b>")
    meta = [f"{g('period', l)}: {fdate(P['start'], l)} — {fdate(P['end'], l)}", f"{g('normal', l)}: {S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]}", f"{g('source', l)}: {S.SOURCE_LABEL} (C3S/ECMWF)"]
    if updated_txt: meta.append(f"{g('updated', l)}: {updated_txt}")
    syn = f"⚠️ <b>{SYNTH[l]}</b>\n" if res.get('synthetic') else ''
    short = '\n\n'.join(x for x in [syn + head, quote(esc(c)), '\n'.join(lines), '\n'.join(rb)] if x)
    full = '\n\n'.join(x for x in [syn + head, quote(esc(c)), '\n'.join(lines), '\n'.join(rb), '\n'.join(esc(x) for x in meta), f"<i>{esc(DISCLAIMER[l])}</i>"] if x)
    return short, full
