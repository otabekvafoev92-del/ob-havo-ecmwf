"""Osmon · the professional light designs (demo, 23.12.2026): the 14 days and the meteogram. Light background, white cards, the navy brand panel.
  days14(P, L, path)      1080 × 2280: two blocks of 7 days (the second marked: higher uncertainty), full weekday and month names, min/max on one scale
                          with the 0 °C mark, precipitation type and amount, wind speed and direction
  meteogram(P, L, path)   1080 × 2400: 8 panels on one time axis at the model's own steps — weather, temperature + dew point, precipitation
                          (rain / snow, water equivalent, the total), wind (10 m speed, gusts, WMO barbs), pressure (MSL), humidity, cloud by level, snow depth (cm)
Deterministic ECMWF IFS only: no probability ranges are drawn (ENS percentiles only when ENS data are used — not in this version).
"""
import datetime as dt, math, pathlib, sys
import cairocffi as cairo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'brand')); import wxicons as WX
NAVY = (0.071, 0.125, 0.22); NAVY2 = (0.11, 0.19, 0.33); PAGE = (0.925, 0.945, 0.965); CARD = (1, 1, 1); INK = (0.09, 0.14, 0.23); GREY = (0.42, 0.47, 0.55)
LIGHT = (0.86, 0.89, 0.93); GOLD = (0.98, 0.74, 0.24); WARM = (0.86, 0.42, 0.10); COLD = (0.13, 0.42, 0.82); ZERO = (0.40, 0.44, 0.50); AMBER = (0.93, 0.62, 0.10)
RAIN = (0.20, 0.52, 0.90); SNOW = (0.62, 0.78, 0.98); DEW = (0.16, 0.60, 0.45); PRES = (0.45, 0.30, 0.75); RH = (0.10, 0.55, 0.60)
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
WDL = {'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'], 'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba']}
TX = {
    'ru': dict(d14='Прогноз на 14 дней', w1='Первая неделя', w2='Вторая неделя', unc='неопределённость выше', unc_note='Вторая неделя: прогноз менее надёжен — значения ориентировочные (детерминированная модель, без ансамбля).',
               mm='мм', ms='м/с', rain='дождь', snow='снег', mix='дождь со снегом', dry='без осадков', gust='порывы', mg='Метеограмма', period='7 суток',
               p1='Погодные условия', p2='Температура, °C (2 м) и точка росы', p3='Осадки, мм за интервал модели (водный эквивалент)', p4='Ветер на высоте 10 м, м/с · порывы',
               p5='Давление, приведённое к уровню моря, гПа', p6='Относительная влажность, %', p7='Облачность по ярусам, %', p8='Снежный покров: глубина, см',
               tot='Сумма за период', incl='в т. ч. снег', t2='температура', td='точка росы', ws='скорость', wg='порывы', barbs='Символы WMO: короткое перо — 2,5 м/с, длинное — 5 м/с, флажок — 25 м/с; ветер дует со стороны древка',
               hi='верхняя', mid='средняя', lo='нижняя', all='общая', nosnow='снежного покрова нет', steps='шаг модели: 3 ч до 144 ч, затем 6 ч',
               centre='Прогноз для центра', src='Источник: ECMWF Open Data · модель ECMWF IFS', run='прогон', upd='обновлено', res2='резервная сетка', m='м',
               note='Материал подготовлен Osmon на основе численных метеорологических моделей и не является официальным прогнозом Узгидромета. За официальной информацией обращайтесь в Узгидромет.'),
    'uz': dict(d14='14 kunlik prognoz', w1='Birinchi hafta', w2='Ikkinchi hafta', unc='noaniqlik yuqoriroq', unc_note='Ikkinchi hafta: prognoz kamroq ishonchli — qiymatlar taxminiy (deterministik model, ansamblsiz).',
               mm='mm', ms='m/s', rain='yomg‘ir', snow='qor', mix='qor aralash yomg‘ir', dry='yog‘insiz', gust='kuchayishi', mg='Meteogramma', period='7 sutka',
               p1='Ob-havo sharoiti', p2='Harorat, °C (2 m) va shudring nuqtasi', p3='Yog‘in, model oralig‘ida mm (suv ekvivalenti)', p4='10 m balandlikdagi shamol, m/s · kuchayishi',
               p5='Dengiz sathiga keltirilgan bosim, gPa', p6='Nisbiy namlik, %', p7='Yaruslar bo‘yicha bulutlilik, %', p8='Qor qoplami: chuqurligi, sm',
               tot='Davr uchun jami', incl='shu jumladan qor', t2='harorat', td='shudring nuqtasi', ws='tezlik', wg='kuchayishi', barbs='WMO belgilari: qisqa pat — 2,5 m/s, uzun — 5 m/s, bayroqcha — 25 m/s; shamol dasta tomonidan esadi',
               hi='yuqori', mid='o‘rta', lo='past', all='umumiy', nosnow='qor qoplami yo‘q', steps='model qadami: 144 soatgacha 3 soat, keyin 6 soat',
               centre='Prognoz markaz uchun', src='Manba: ECMWF Open Data · ECMWF IFS modeli', run='hisob', upd='yangilandi', res2='zaxira to‘ri', m='m',
               note='Material Osmon tomonidan sonli meteorologik modellar asosida tayyorlangan va O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy ma’lumot uchun O‘zgidrometga murojaat qiling.'),
}


def deg(t): r = int(round(t)); return '0°' if r == 0 else (f'+{r}°' if r > 0 else f'−{-r}°')
def tcol(t): r = int(round(t)); return WARM if r > 0 else COLD if r < 0 else ZERO
def num(x, n=1): return f'{x:.{n}f}'.replace('.', ',')
def dname(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"


def font(ctx, size, bold=False):
    ctx.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(size)


def text(ctx, s, x, y, size, color=INK, bold=False, align='l'):
    font(ctx, size, bold); e = ctx.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    ctx.set_source_rgb(*color); ctx.move_to(xx, y); ctx.show_text(s); return e[4]


def tw(ctx, s, size, bold=False): font(ctx, size, bold); return ctx.text_extents(s)[4]


def wrap(ctx, s, x, y, size, width, color=GREY, lh=1.35):
    font(ctx, size); line = ''
    for w in s.split():
        t = (line + ' ' + w).strip()
        if ctx.text_extents(t)[4] > width and line: text(ctx, line, x, y, size, color); y += size * lh; line = w
        else: line = t
    if line: text(ctx, line, x, y, size, color); y += size * lh
    return y


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path(); ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); ctx.close_path()


def card(ctx, x, y, w, h, fill=CARD, r=18):
    ctx.save(); rrect(ctx, x, y + 3, w, h, r); ctx.set_source_rgba(0.1, 0.18, 0.3, 0.06); ctx.fill(); rrect(ctx, x, y, w, h, r); ctx.set_source_rgb(*fill); ctx.fill(); ctx.restore()


def logo(ctx, x, y, h):
    r = h * 0.36; cx = x + h * 0.5; base = y + h * 0.58
    ctx.save(); ctx.rectangle(x, y, h, base - y); ctx.clip()
    g = cairo.LinearGradient(0, base - r, 0, base); g.add_color_stop_rgb(0, 1.0, 0.80, 0.35); g.add_color_stop_rgb(1, 0.98, 0.62, 0.18)
    ctx.arc(cx, base, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (ww, c) in enumerate([(0.92, (0.45, 0.75, 1.0)), (0.62, (0.28, 0.55, 0.95))]):
        yy = base + h * (0.08 + k * 0.15); ctx.set_line_width(h * 0.09); ctx.set_source_rgb(*c)
        ctx.move_to(cx - ww * h / 2, yy); ctx.curve_to(cx - ww * h / 4, yy - h * 0.05, cx + ww * h / 4, yy - h * 0.05, cx + ww * h / 2, yy); ctx.stroke()
    text(ctx, 'osmon', x + h * 1.12, y + h * 0.72, h * 0.62, (1, 1, 1), True)


def arrow(ctx, cx, cy, deg_from, size, color=INK):
    a = math.radians(deg_from + 180); ctx.save(); ctx.translate(cx, cy); ctx.rotate(a)
    ctx.move_to(0, -size); ctx.line_to(size * 0.55, size * 0.7); ctx.line_to(0, size * 0.35); ctx.line_to(-size * 0.55, size * 0.7); ctx.close_path()
    ctx.set_source_rgb(*color); ctx.fill(); ctx.restore()


def barb(ctx, cx, cy, ms, deg_from, L=34, color=INK):
    """the WMO wind barb: the staff points to where the wind comes FROM; half barb 5 kt, full 10 kt, pennant 50 kt (1 kt = 0.514 m/s)"""
    kt = ms / 0.5144; ctx.save(); ctx.translate(cx, cy); ctx.rotate(math.radians(deg_from)); ctx.set_source_rgb(*color); ctx.set_line_width(2.2); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if kt < 2.5: ctx.arc(0, 0, 6, 0, 2 * math.pi); ctx.stroke(); ctx.restore(); return
    ctx.move_to(0, 0); ctx.line_to(0, -L); ctx.stroke(); k = int(round(kt / 5.0)) * 5; y = -L
    while k >= 50: ctx.move_to(0, y); ctx.line_to(12, y + 4); ctx.line_to(0, y + 9); ctx.close_path(); ctx.fill(); y += 11; k -= 50
    while k >= 10: ctx.move_to(0, y); ctx.line_to(13, y - 6); ctx.stroke(); y += 7; k -= 10
    if k >= 5: yy = y + (4 if y == -L else 0); ctx.move_to(0, yy); ctx.line_to(7, yy - 3.5); ctx.stroke()
    ctx.restore()


def brand_panel(ctx, W, P, L, title, sub):
    ctx.rectangle(0, 0, W, 300); g = cairo.LinearGradient(0, 0, W, 300); g.add_color_stop_rgb(0, *NAVY); g.add_color_stop_rgb(1, *NAVY2); ctx.set_source(g); ctx.fill()
    logo(ctx, W - 56 - 200, 46, 58)
    size = 54
    while tw(ctx, P['name'][L], size, True) > W - 112 - 230 and size > 36: size -= 2
    text(ctx, P['name'][L], 56, 104, size, (1, 1, 1), True)
    text(ctx, P['region'][L], 56, 150, 26, (0.74, 0.81, 0.90))
    text(ctx, title, 56, 206, 32, GOLD, True)
    text(ctx, sub, 56, 252, 24, (0.80, 0.86, 0.94))


def arctic_head(ctx, W, H, P, L, title, sub):
    """the Arctic Blue page and header (the approved 14-day style): the icy gradient, the light-blue header card, the stacked Osmon logo"""
    import render_arctic as A
    g = cairo.LinearGradient(0, 0, W * 0.3, H); g.add_color_stop_rgb(0, 0.90, 0.95, 0.99); g.add_color_stop_rgb(1, 0.95, 0.97, 0.99); ctx.set_source(g); ctx.paint()
    ctx.save(); A.rrect(ctx, 36, 32, W - 72, 238, 30); ctx.clip()
    hg = cairo.LinearGradient(36, 32, W - 36, 270); hg.add_color_stop_rgb(0, 0.80, 0.91, 0.98); hg.add_color_stop_rgb(1, 0.88, 0.95, 0.99); ctx.set_source(hg); ctx.paint()
    ctx.arc(W + 120, 440, 420, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.45); ctx.fill(); ctx.restore()
    text(ctx, P['region'][L].upper(), 72, 82, 21, A.BLUE_T, True)
    size = 54
    while tw(ctx, P['name'][L], size, True) > W - 144 - 230 and size > 36: size -= 2
    text(ctx, P['name'][L], 72, 142, size, A.INK, True); text(ctx, title, 72, 190, 32, A.BLUE_T, True); text(ctx, sub, 72, 232, 22, A.SUB)
    A.logo(ctx, W - 160, 52, 1.0)


def land_head(ctx, W, H, P, L, title, sub):
    """the Arctic Blue header for the landscape meteogram: one low card — region, name, then the title and period on one line"""
    import render_arctic as A
    g = cairo.LinearGradient(0, 0, W * 0.3, H); g.add_color_stop_rgb(0, 0.90, 0.95, 0.99); g.add_color_stop_rgb(1, 0.95, 0.97, 0.99); ctx.set_source(g); ctx.paint()
    ctx.save(); A.rrect(ctx, 16, 16, W - 32, 140, 24); ctx.clip()
    hg = cairo.LinearGradient(16, 16, W - 16, 156); hg.add_color_stop_rgb(0, 0.80, 0.91, 0.98); hg.add_color_stop_rgb(1, 0.88, 0.95, 0.99); ctx.set_source(hg); ctx.paint()
    ctx.arc(W + 60, 330, 380, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.45); ctx.fill(); ctx.restore()
    text(ctx, P['region'][L].upper(), 44, 50, 17, A.BLUE_T, True)
    text(ctx, P['name'][L], 44, 96, 40, A.INK, True)
    x = 44 + tw(ctx, title, 24, True); text(ctx, title, 44, 136, 24, A.BLUE_T, True); text(ctx, '  ·  ' + sub, x, 136, 18, A.SUB)
    A.logo(ctx, W - 120, 28, 0.82)


def footer(ctx, W, H, P, L, y):
    X = TX[L]; m = P['meta']; run = dt.datetime.fromisoformat(m['run'].replace('Z', '')); made = dt.datetime.fromisoformat(m['made'].replace('Z', '')) + dt.timedelta(hours=5)
    res = '0,1°' if m['res'] == '0p1' else f"0,25° ({X['res2']})"
    ctx.set_source_rgb(*LIGHT); ctx.rectangle(40, y, W - 80, 2); ctx.fill()
    y = wrap(ctx, f"{X['centre']}: {P['centre'][L]} · {num(P['lat'], 2)}° N, {num(P['lon'], 2)}° E · {P['elev']} {X['m']}", 40, y + 36, 21, W - 80, INK)
    y = wrap(ctx, f"{X['src']} {res} · {X['run']} {dname(run, L)} {run:%H} UTC · {X['upd']} {dname(made, L)} {made:%H:%M} (UTC+5)", 40, y + 2, 21, W - 80, GREY)
    wrap(ctx, X['note'], 40, y + 2, 19, W - 80, GREY)


def save_cropped(surf, W, H, path):
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, W, int(H)); c = cairo.Context(out); c.set_source_surface(surf, 0, 0); c.paint(); out.write_to_png(str(path))


def ptxt(d, L):
    X = TX[L]
    if d['p'] < 0.1: return X['dry']
    k = X['snow'] if d['s'] >= 0.7 * d['p'] else X['mix'] if d['s'] >= 0.2 * d['p'] else X['rain']
    return f"{num(d['p'])} {X['mm']} · {k}"


def days14(P, L, path):
    X = TX[L]; D = P['days'][:14]
    if len(D) < 8: return False
    W, H = 1080, 2700; surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf); ctx.set_source_rgb(*PAGE); ctx.paint()
    d0, d1 = dt.date.fromisoformat(D[0]['d']), dt.date.fromisoformat(D[-1]['d'])
    brand_panel(ctx, W, P, L, X['d14'], f"{dname(d0, L)} – {dname(d1, L)} · UTC+5")
    lo = math.floor(min(d['tmin'] for d in D) - 1); hi = math.ceil(max(d['tmax'] for d in D) + 1)
    x0, x1 = 448, 600; sx = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    y = 330; RH_ = 112
    for blk, rows in ((1, D[:7]), (2, D[7:14])):
        if not rows: continue
        text(ctx, X['w1'] if blk == 1 else X['w2'], 40, y + 34, 32, INK, True)
        if blk == 2:
            wbadge = tw(ctx, X['unc'], 22, True) + 28; bx = 40 + tw(ctx, X['w2'], 32, True) + 18
            rrect(ctx, bx, y + 8, wbadge, 34, 17); ctx.set_source_rgb(1.0, 0.93, 0.80); ctx.fill(); text(ctx, X['unc'], bx + 14, y + 32, 22, (0.62, 0.38, 0.02), True)
        y += 58
        if blk == 1:
            for xx, tt in ((448, ('Мин' if L == 'ru' else 'Min')), (612, ('Макс' if L == 'ru' else 'Maks')), (700, ('Осадки' if L == 'ru' else 'Yog‘in')), (900, ('Ветер' if L == 'ru' else 'Shamol'))):
                text(ctx, tt, xx if xx != 448 else xx - 12, y - 10, 18, GREY, False, 'r' if xx == 448 else 'l')
        for d in rows:
            dd = dt.date.fromisoformat(d['d']); card(ctx, 32, y, W - 64, RH_ - 12, CARD if blk == 1 else (1.0, 0.988, 0.965)); cy = y + (RH_ - 12) / 2
            text(ctx, WDL[L][dd.weekday()], 60, cy - 6, 29, INK, True); text(ctx, dname(dd, L), 60, cy + 28, 23, GREY)
            k = WX.kind_of(d['c'], d['p'], d['s'], False, hours=24, ptype=d.get('pt'), wind_ms=d.get('w')); WX.draw(ctx, k, 330, cy, 76, 'light')
            text(ctx, deg(d['tmin']), x0 - 12, cy + 11, 30, tcol(d['tmin']), True, 'r')
            rrect(ctx, x0, cy - 6, x1 - x0, 12, 6); ctx.set_source_rgb(*LIGHT); ctx.fill()
            a, b_ = sx(d['tmin']), max(sx(d['tmax']), sx(d['tmin']) + 12); g = cairo.LinearGradient(x0, 0, x1, 0); z = (0 - lo) / (hi - lo)
            if 0 < z < 1: g.add_color_stop_rgb(0, *COLD); g.add_color_stop_rgb(z, 0.72, 0.76, 0.82); g.add_color_stop_rgb(1, *WARM)
            else: g.add_color_stop_rgb(0, *(COLD if hi <= 0 else (0.72, 0.76, 0.82))); g.add_color_stop_rgb(1, *((0.72, 0.76, 0.82) if hi <= 0 else WARM))
            rrect(ctx, a, cy - 6, b_ - a, 12, 6); ctx.set_source(g); ctx.fill()
            if 0 < z < 1: ctx.set_source_rgb(*ZERO); ctx.rectangle(sx(0) - 1.5, cy - 17, 3, 34); ctx.fill()
            text(ctx, deg(d['tmax']), x1 + 12, cy + 11, 30, tcol(d['tmax']), True)
            if d['p'] >= 0.1:
                kk = X['snow'] if d['s'] >= 0.7 * d['p'] else X['mix'] if d['s'] >= 0.2 * d['p'] else X['rain']
                text(ctx, f"{num(d['p'])} {X['mm']}", 700, cy - 4, 25, RAIN, True); text(ctx, kk, 700, cy + 26, 20, GREY)
            else: text(ctx, X['dry'], 700, cy + 9, 21, GREY)
            arrow(ctx, 900, cy - 12, d.get('dir') or 0, 11, INK) if d.get('dir') is not None else None
            text(ctx, f"{d['w']:.0f} {X['ms']}", 920, cy - 4, 24, INK, True)
            if d.get('g') and d['g'] >= 10 and d['g'] > d['w'] + 3: text(ctx, f"{X['gust']} {d['g']:.0f}", 900, cy + 26, 19, GREY)
            y += RH_
        y += 18
    if len(D) > 7: y = wrap(ctx, '⚠ ' + X['unc_note'], 40, y + 6, 22, W - 80, (0.62, 0.38, 0.02))
    y = wrap(ctx, ('Шкала температуры общая для 14 дней; вертикальная отметка — 0 °C.' if L == 'ru' else 'Harorat shkalasi 14 kun uchun umumiy; vertikal belgi — 0 °C.'), 40, y + 4, 20, W - 80, GREY)
    Hf = y + 210; footer(ctx, W, Hf, P, L, Hf - 196); save_cropped(surf, W, Hf, path); return True


def meteogram(P, L, path, arctic=False, land=False):
    """land: the landscape page (the owner, 23.12.2026) — drawn at 1920 wide and saved ×1.25 (2400 px), the same 8 panels on one wide time axis"""
    X = TX[L]; S = P['pro']; n = len(S['t'])
    if n < 6: return False
    SC = 1.25 if land else 1
    W, H = (1920, 1500) if land else (1080, 3000); surf = cairo.ImageSurface(cairo.FORMAT_RGB24, int(W * SC), int(H * SC)); ctx = cairo.Context(surf); ctx.scale(SC, SC)
    ts = [dt.datetime.fromisoformat(t) for t in S['t']]; h = S['h']
    sub = f"{num(P['lat'], 2)}° N, {num(P['lon'], 2)}° E · {P['elev']} {X['m']} · {dname(ts[0].date(), L)} – {dname(ts[-1].date(), L)} · UTC+5"
    if land: land_head(ctx, W, H, P, L, f"{X['mg']} · {X['period']}", sub)
    elif arctic: arctic_head(ctx, W, H, P, L, f"{X['mg']} · {X['period']}", sub)
    else: ctx.set_source_rgb(*PAGE); ctx.paint(); brand_panel(ctx, W, P, L, f"{X['mg']} · {X['period']}", sub)
    L0, R0 = (100, W - 36) if land else (112, W - 44); t0, t1 = h[0], h[-1]; x = lambda hh: L0 + (hh - t0) / (t1 - t0) * (R0 - L0); xi = lambda i: x(h[i])
    if land: PAN = [('p1', 96), ('p2', 140), ('p3', 70), ('p4', 120), ('p5', 60), ('p6', 54), ('p7', 72), ('p8', 40)]; y, TS, GAP, C0 = 176, 26, 10, 168
    else: PAN = [('p1', 132), ('p2', 300), ('p3', 210), ('p4', 280), ('p5', 170), ('p6', 150), ('p7', 190), ('p8', 140)]; y, TS, GAP, C0 = 330, 34, 30, 316
    boxes = {}
    for k, hh in PAN: boxes[k] = (y + TS, y + TS + hh); y += TS + hh + GAP
    top_all, bot_all = boxes['p1'][0], boxes['p8'][1]
    card(ctx, 16 if land else 24, C0, W - (32 if land else 48), bot_all - C0 + (14 if land else 22), CARD, 22)
    # day / night: night shaded across every panel; the days' full names over panel 1
    for i in range(n - 1):
        if ts[i].hour >= 18 or ts[i].hour < 6:
            ctx.set_source_rgba(0.40, 0.50, 0.68, 0.07); ctx.rectangle(xi(i), top_all - 6, xi(i + 1) - xi(i), bot_all - top_all + 6); ctx.fill()
    days = {}
    for i, t in enumerate(ts): days.setdefault(t.date(), []).append(i)
    for d, ix in days.items():
        xa = xi(ix[0]) if ts[ix[0]].hour <= 3 else None
        if xa is not None: ctx.set_source_rgba(*NAVY, 0.30); ctx.rectangle(xa - 0.75, top_all - 6, 1.5, bot_all - top_all + 6); ctx.fill()
        xs = [xi(i) for i in ix]; xm = (min(xs) + max(xs)) / 2; span = max(xs) - min(xs)
        if land and span > 120:   # the label kept inside the panel (the last day is often short)
            lab = f"{WDL[L][d.weekday()]}, {dname(d, L)}"; hw = tw(ctx, lab, 16, True) / 2 + 6
            text(ctx, lab, min(max(xm, L0 + hw), R0 - hw), top_all + 16, 16, INK, True, 'c')
        elif not land and span > 80:
            text(ctx, WDL[L][d.weekday()], xm, top_all - 2 + 22, 17, INK, True, 'c'); text(ctx, dname(d, L), xm, top_all + 42, 16, GREY, False, 'c')
    def title(k): text(ctx, X[k], L0, boxes[k][0] - 12, 20, INK, True)
    def grid(k, lo, hi, step, fmt=lambda v: f'{v:.0f}'):
        a, b_ = boxes[k]; v = math.ceil(lo / step) * step
        while v <= hi + 1e-9:
            yy = b_ - (v - lo) / (hi - lo) * (b_ - a); ctx.set_source_rgb(0.90, 0.92, 0.95); ctx.rectangle(L0, yy, R0 - L0, 1); ctx.fill()
            text(ctx, fmt(v), L0 - 10, yy + 6, 16, GREY, False, 'r'); v += step
        ctx.set_source_rgb(0.80, 0.84, 0.89); ctx.rectangle(L0, b_, R0 - L0, 1.2); ctx.fill()
        return lambda val: b_ - (val - lo) / (hi - lo) * (b_ - a)
    def poly(vals, Y, color, w=3, dash=None):
        ctx.set_source_rgb(*color); ctx.set_line_width(w); ctx.set_dash(dash or []); first = True
        for i, v in enumerate(vals):
            if v is None: first = True; continue
            (ctx.move_to if first else ctx.line_to)(xi(i), Y(v)); first = False
        ctx.stroke(); ctx.set_dash([])
    # 1. weather
    title('p1'); a, b_ = boxes['p1']
    for i in range(1, n):   # two icons a day: the night (around 02:00) and the day (around 14:00), each for its model interval
        if ts[i].hour not in (2, 14) and not (h[i] - h[i - 1] == 6 and ts[i].hour in (5, 17)): continue
        if xi(i) < L0 + 20 or xi(i) > R0 - 20: continue
        night = ts[i].hour < 6
        k = WX.kind_of(S['C'][i] or 0, S['P'][i], S['S'][i], night, hours=h[i] - h[i - 1], ptype=S['pt'][i]); WX.draw(ctx, k, xi(i), a + (50 if land else 86), 40 if land else 52, 'light')
    for i in range(n):
        if ts[i].hour in (0, 12) and L0 <= xi(i) <= R0: text(ctx, f"{ts[i]:%H}", xi(i), b_ - 2, 14, GREY, False, 'c')
    # 2. temperature
    title('p2'); vals = [v for v in S['T'] + S['Td'] if v is not None]; lo = math.floor(min(vals) - 1); hi = math.ceil(max(S['T']) + 2)
    Y = grid('p2', lo, hi, 2 if hi - lo <= 16 else 5, lambda v: deg(v))
    if lo < 0 < hi: ctx.set_source_rgb(*COLD); ctx.set_line_width(1.6); ctx.set_dash([7, 5]); ctx.move_to(L0, Y(0)); ctx.line_to(R0, Y(0)); ctx.stroke(); ctx.set_dash([]); text(ctx, '0 °C', R0 - 4, Y(0) - 6, 15, COLD, True, 'r')
    poly(S['Td'], Y, DEW, 2, [6, 4])
    for clip_warm in (True, False):   # the curve: warm above 0 °C, cold below
        ctx.save(); a2, b2 = boxes['p2']; y0 = Y(0) if lo < 0 < hi else (b2 if lo >= 0 else a2)
        ctx.rectangle(L0, a2 - 10, R0 - L0, y0 - a2 + 10) if clip_warm else ctx.rectangle(L0, y0, R0 - L0, b2 - y0 + 10); ctx.clip()
        poly(S['T'], Y, WARM if clip_warm else COLD, 3.5); ctx.restore()
    for d, ix in days.items():
        ixx = [i for i in ix if S['T'][i] is not None]
        if len(ixx) < 3: continue
        imx = max(ixx, key=lambda i: S['T'][i]); imn = min(ixx, key=lambda i: S['T'][i])
        for i, up in ((imx, True), (imn, False)):
            ctx.arc(xi(i), Y(S['T'][i]), 4.5, 0, 2 * math.pi); ctx.set_source_rgb(*tcol(S['T'][i])); ctx.fill()
            text(ctx, deg(S['T'][i]), xi(i), Y(S['T'][i]) + (-10 if up else 22), 17, tcol(S['T'][i]), True, 'c')
    lx = R0 - 330; ctx.set_source_rgb(*WARM); ctx.rectangle(lx, boxes['p2'][0] - 20, 26, 4); ctx.fill(); text(ctx, X['t2'], lx + 32, boxes['p2'][0] - 13, 15, GREY)
    ctx.set_source_rgb(*DEW); ctx.rectangle(lx + 150, boxes['p2'][0] - 20, 26, 3); ctx.fill(); text(ctx, X['td'], lx + 182, boxes['p2'][0] - 13, 15, GREY)
    # 3. precipitation: one bar per model interval, its width the interval; snow part on top of the rain part (the total counted once)
    title('p3'); mx = max(1.0, max(S['P']) * 1.25); Y = grid('p3', 0, mx, max(0.5, round(mx / 4 * 2) / 2), lambda v: num(v))
    for i in range(1, n):
        pr, sn = S['P'][i], min(S['S'][i], S['P'][i])
        if pr < 0.05: continue
        xa, xb = xi(i - 1) + 1.5, xi(i) - 1.5; ctx.set_source_rgb(*RAIN); ctx.rectangle(xa, Y(pr - sn), xb - xa, Y(0) - Y(pr - sn)); ctx.fill()
        if sn > 0: ctx.set_source_rgb(*SNOW); ctx.rectangle(xa, Y(pr), xb - xa, Y(pr - sn) - Y(pr)); ctx.fill()
    tp, ts_ = sum(S['P'][1:]), sum(S['S'][1:])
    lx = R0 - 300; ctx.set_source_rgb(*RAIN); ctx.rectangle(lx, boxes['p3'][0] - 22, 14, 14); ctx.fill(); text(ctx, X['rain'], lx + 20, boxes['p3'][0] - 10, 15, GREY)
    ctx.set_source_rgb(*SNOW); ctx.rectangle(lx + 110, boxes['p3'][0] - 22, 14, 14); ctx.fill(); text(ctx, X['snow'], lx + 130, boxes['p3'][0] - 10, 15, GREY)
    text(ctx, f"{X['tot']}: {num(tp)} {X['mm']}" + (f" ({X['incl']} {num(ts_)} {X['mm']})" if ts_ >= 0.1 else ''), L0 + 8, boxes['p3'][0] + 20, 17, INK, True)
    # 4. wind
    title('p4'); mx = max(6, max((g or 0) for g in S['G'] + S['W']) * 1.15); a4, b4 = boxes['p4']; Yw = lambda v: b4 - v / mx * (b4 - a4 - (50 if land else 56))
    v = 0; step = 5 if mx > 14 else 2
    while v <= mx: yy = Yw(v); ctx.set_source_rgb(0.90, 0.92, 0.95); ctx.rectangle(L0, yy, R0 - L0, 1); ctx.fill(); text(ctx, f'{v}', L0 - 10, yy + 6, 16, GREY, False, 'r'); v += step
    poly(S['G'], Yw, (0.55, 0.60, 0.68), 2, [5, 4]); poly(S['W'], Yw, NAVY, 3)
    last = -99
    for i in range(n):
        if xi(i) - last >= 40 and L0 + 14 < xi(i) < R0 - 14 and S['W'][i] is not None and S['D'][i] is not None: barb(ctx, xi(i), a4 + (24 if land else 40), S['W'][i], S['D'][i], 24 if land else 30, NAVY); last = xi(i)
    lx = R0 - 300; ctx.set_source_rgb(*NAVY); ctx.rectangle(lx, a4 - 20, 26, 4); ctx.fill(); text(ctx, X['ws'], lx + 32, a4 - 13, 15, GREY)
    ctx.set_source_rgb(0.55, 0.60, 0.68); ctx.rectangle(lx + 130, a4 - 20, 26, 3); ctx.fill(); text(ctx, X['wg'], lx + 162, a4 - 13, 15, GREY)
    if not land: wrap(ctx, X['barbs'], L0, b4 + 22, 14, R0 - L0, GREY)
    # 5. pressure
    title('p5'); vv = [v for v in S['MSL'] if v is not None]; lo = math.floor(min(vv) - 1); hi = math.ceil(max(vv) + 1); Y = grid('p5', lo, hi, max(1, round((hi - lo) / (2 if land else 3)))); poly(S['MSL'], Y, PRES, 3)
    # 6. humidity
    title('p6'); Y = grid('p6', 0, 100, 50 if land else 25); a6, b6 = boxes['p6']; ctx.move_to(xi(0), b6)
    for i in range(n): ctx.line_to(xi(i), Y(S['RH'][i] or 0))
    ctx.line_to(xi(n - 1), b6); ctx.close_path(); ctx.set_source_rgba(*RH, 0.16); ctx.fill(); poly(S['RH'], Y, RH, 2.5)
    # 7. cloud by level: three strips (high, mid, low; the darker the cover) and the total as its own strip — never summed
    title('p7'); a7, b7 = boxes['p7']; rows = [(X['hi'], S['HC']), (X['mid'], S['MC']), (X['lo'], S['LC']), (X['all'], S['C'])]; rh_ = (b7 - a7) / 4
    for r, (nm, vals) in enumerate(rows):
        yy = a7 + r * rh_; text(ctx, nm, L0 - 10, yy + rh_ / 2 + 5, 15, GREY, False, 'r')
        for i in range(1, n):
            vq = vals[i] if vals and vals[i] is not None else None
            if vq is None: continue
            ctx.set_source_rgba(0.30, 0.36, 0.46, 0.08 + 0.80 * vq / 100); ctx.rectangle(xi(i - 1), yy + 3, xi(i) - xi(i - 1), rh_ - 6); ctx.fill()
        ctx.set_source_rgb(0.90, 0.92, 0.95); ctx.rectangle(L0, yy + rh_, R0 - L0, 1); ctx.fill()
    # 8. snow depth (cm, physical depth from the model's snow water and density)
    title('p8'); a8, b8 = boxes['p8']; sdv = [v for v in S['SD'] if v is not None]; sdmax = max(sdv) if sdv else 0
    if sdmax < 0.5: text(ctx, X['nosnow'], (L0 + R0) / 2, (a8 + b8) / 2 + 8, 20, GREY, False, 'c'); ctx.set_source_rgb(0.80, 0.84, 0.89); ctx.rectangle(L0, b8, R0 - L0, 1.2); ctx.fill()
    else:
        Y = grid('p8', 0, max(2, sdmax * 1.2), max(1, round(sdmax / 3))); ix = [i for i in range(n) if S['SD'][i] is not None]
        ctx.move_to(xi(ix[0]), b8)
        for i in ix: ctx.line_to(xi(i), Y(S['SD'][i]))
        ctx.line_to(xi(ix[-1]), b8); ctx.close_path(); ctx.set_source_rgba(*SNOW, 0.6); ctx.fill(); poly(S['SD'], Y, (0.35, 0.55, 0.85), 2.5)
    card_bottom = bot_all + 22 + 316 - 316
    if land:   # one compact footer: the barbs key and the model steps, then the centre, the source and the note
        text(ctx, X['barbs'], 28, bot_all + 46, 15, GREY); text(ctx, X['steps'], W - 28, bot_all + 46, 15, GREY, False, 'r')
        Hf = bot_all + 60 + 140; footer(ctx, W, Hf, P, L, bot_all + 60); save_cropped(surf, int(W * SC), int(Hf * SC), path); return True
    text(ctx, X['steps'], R0, bot_all + 60, 16, GREY, False, 'r')
    Hf = bot_all + 80 + 200; footer(ctx, W, Hf, P, L, Hf - 196); save_cropped(surf, W, Hf, path); return True
