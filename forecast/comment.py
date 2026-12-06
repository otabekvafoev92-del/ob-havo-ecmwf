"""A short analysis and conclusion for one territory and one decade (ru/uz/en), only from what the ensemble supports: temperature signal, snow, precipitation, reliability."""
from reanalysis.texts.build import num

W = {
    'ru': dict(warm='теплее нормы на {a} °C (вероятность {p}%)', cold='холоднее нормы на {a} °C (вероятность {p}%)', near='температура около нормы', nos='по температуре явного сигнала нет',
               s3='снег вероятен ({p}%), в среднем {d} дн. со снегом', s2='снег возможен ({p}%), до {d} дн.', s1='снег маловероятен ({p}%)', s0='снега почти не ожидается',
               wet='осадков больше нормы (~{mm} мм)', dry='осадков меньше нормы (~{mm} мм)', pn='осадки ~{mm} мм, около нормы', pns='осадки ~{mm} мм, явного сигнала нет',
               c_mild='Вывод: мягкая декада, осадки скорее дождём, снег — эпизодически ночью и в предгорьях.', c_warm_snow='Вывод: теплее обычного, но с эпизодами снега, особенно ночью и в горах.',
               c_winter='Вывод: зимняя декада со снегом, возможен гололёд.', c_cold='Вывод: холодная декада с морозами.', c_dry='Вывод: сухо и без снега.', c_plain='Вывод: погода близка к обычной для этих дней.',
               low=' Прогноз ориентировочный: надёжность на этот срок низкая.', mid=' Надёжность средняя.'),
    'uz': dict(warm='me’yordan {a} °C iliqroq (ehtimol {p}%)', cold='me’yordan {a} °C sovuqroq (ehtimol {p}%)', near='harorat me’yor atrofida', nos='harorat bo‘yicha aniq signal yo‘q',
               s3='qor yog‘ishi ehtimoli yuqori ({p}%), o‘rtacha {d} kun', s2='qor yog‘ishi mumkin ({p}%), {d} kungacha', s1='qor ehtimoli past ({p}%)', s0='qor deyarli kutilmaydi',
               wet='yog‘in me’yordan ko‘p (~{mm} mm)', dry='yog‘in me’yordan kam (~{mm} mm)', pn='yog‘in ~{mm} mm, me’yor atrofida', pns='yog‘in ~{mm} mm, aniq signal yo‘q',
               c_mild='Xulosa: mo‘tadil o‘n kunlik, yog‘in asosan yomg‘ir, qor — kechasi va tog‘oldi hududlarida vaqti-vaqti bilan.', c_warm_snow='Xulosa: odatdagidan iliq, lekin qor ham bo‘lishi mumkin, ayniqsa kechasi va tog‘larda.',
               c_winter='Xulosa: qorli qishki o‘n kunlik, yaxmalak bo‘lishi mumkin.', c_cold='Xulosa: sovuq o‘n kunlik, ayozli.', c_dry='Xulosa: quruq va qorsiz.', c_plain='Xulosa: ob-havo shu kunlar uchun odatdagidek.',
               low=' Prognoz taxminiy: bu muddat uchun ishonchlilik past.', mid=' Ishonchlilik o‘rtacha.'),
    'en': dict(warm='{a} °C warmer than normal ({p}% probability)', cold='{a} °C colder than normal ({p}% probability)', near='temperature near normal', nos='no clear temperature signal',
               s3='snow likely ({p}%), about {d} snowy days', s2='snow possible ({p}%), up to {d} days', s1='snow unlikely ({p}%)', s0='hardly any snow expected',
               wet='wetter than normal (~{mm} mm)', dry='drier than normal (~{mm} mm)', pn='~{mm} mm of precipitation, near normal', pns='~{mm} mm of precipitation, no clear signal',
               c_mild='Conclusion: a mild decade, precipitation mostly as rain, snow only now and then at night and in the foothills.', c_warm_snow='Conclusion: warmer than usual, but with spells of snow, especially at night and in the mountains.',
               c_winter='Conclusion: a wintry decade with snow, icy roads possible.', c_cold='Conclusion: a cold, frosty decade.', c_dry='Conclusion: dry and snow-free.', c_plain='Conclusion: weather close to usual for these days.',
               low=' Indicative only: low reliability at this range.', mid=' Moderate reliability.'),
}


def comment(d, l, only_c=False, brief=False):
    """d: one territory × decade dict of the forecast JSON."""
    X = W[l]; s = d.get('sig_t'); i = {'above': 2, 'below': 0, 'near': 1}.get(s)
    t = (X['warm'] if s == 'above' else X['cold'] if s == 'below' else X['near']).format(a=num(abs(d['t_anom']), l, 1), p=round(d['prob_t'][i] * 100)) if s else X['nos']
    sp = d.get('snow_prob'); snow = ''
    if sp is not None:
        dd = max(1, round(d.get('snow_days') or 0)); dmax = max(1, round(d.get('snow_p90_days') or dd)); p_ = round(sp * 100)
        snow = (X['s3'].format(p=p_, d=dd) if sp >= 0.7 else X['s2'].format(p=p_, d=dmax) if sp >= 0.4 else X['s1'].format(p=p_) if sp >= 0.15 else X['s0'])
    mm = num(d['p_med'], l, 0); sp_ = d.get('sig_p')
    pr = X['wet' if sp_ == 'above' else 'dry' if sp_ == 'below' else 'pn' if sp_ == 'near' else 'pns'].format(mm=mm)
    body = '; '.join(x for x in (t, snow, pr) if x); body = body[0].upper() + body[1:] + '.'
    tm = d['t_med']; spv = sp or 0
    c = (X['c_winter'] if spv >= 0.6 and tm <= 1 else X['c_warm_snow'] if spv >= 0.4 and s == 'above' else X['c_winter'] if spv >= 0.4 else
         X['c_cold'] if s == 'below' else X['c_dry'] if sp_ == 'below' and spv < 0.15 else X['c_mild'] if tm >= 2 or s == 'above' else X['c_plain'])
    if only_c: return c.split(': ', 1)[1]
    if brief: return f"{(snow or t)[0].upper()}{(snow or t)[1:]} — {c.split(': ', 1)[1][0].lower()}{c.split(': ', 1)[1][1:]}"
    r = d.get('skill_t_r'); rel = '' if r is None else X['low'] if r < 0.3 else X['mid'] if r < 0.5 else ''
    return f"{body} {c}{rel}"
