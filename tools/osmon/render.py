"""Osmon · the pictures of «Погода по районам» (approved design 23.12.2026): vertical 1080×1350, navy, gold / sky blue / white, the Osmon icons.
  days(P, L, path, week=None)   7 days (today in the big block + 6 rows) or one week of the 14 days (week=1|2, 7 rows)
  h72(P, L, path)               the 72 hours: 3-hourly, day/night bands, icons, the temperature curve with the 0 °C line, precipitation bars, wind
  meteogram(P, L, path)         temperature + dew point, precipitation (rain / snow), wind + gusts + direction, pressure, humidity, cloud, snow depth
P: one place of products.py (meta + series + days). Nothing is drawn that the model does not give; missing days are not invented.
"""
import datetime as dt, math, pathlib, sys
import cairocffi as cairo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'brand')); import wxicons as WX
W, H = 1080, 1350
BG0 = (0.055, 0.105, 0.19); BG1 = (0.09, 0.16, 0.27); LINE = (1, 1, 1, 0.09)
WHITE = (1, 1, 1); MUTE = (0.66, 0.73, 0.82); SKY = (0.40, 0.72, 1.0); GOLD = (1.0, 0.78, 0.33); COLD = (0.45, 0.72, 1.0); WARM = (1.0, 0.62, 0.30); NEUT = (0.88, 0.91, 0.95)
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
WD = {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']}
WDL = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']}
TX = {
    'ru': dict(d7='Прогноз на 7 дней', w1='14 дней · первая неделя', w2='14 дней · вторая неделя', today='Сегодня', mm='мм', ms='м/с', head_days='День', head_t='Мин / макс за сутки, °C',
               head_pw='Осадки / ветер', gust='порывы', h72='72 часа', mg='Метеограмма', unc='Вторая неделя: неопределённость прогноза выше — значения ориентировочные.',
               centre='Прогноз для центра', src='Источник: ECMWF Open Data · модель ECMWF IFS', run='прогон', upd='обновлено',
               note='Материал подготовлен Osmon на основе численных метеорологических моделей и не является официальным прогнозом Узгидромета. За официальной информацией обращайтесь в Узгидромет.',
               t='Температура и точка росы, °C', p='Осадки, мм за интервал: дождь · снег', w='Ветер и порывы, м/с', msl='Давление на уровне моря, гПа', rh='Относительная влажность, %',
               c='Облачность: общая · нижняя, %', sd='Снежный покров: высота, см', res_note='резервная сетка', minmax='мин / макс', step='шаг 3 часа', mgsub='5 суток, шаг 3 часа'),
    'uz': dict(d7='7 kunlik prognoz', w1='14 kun · birinchi hafta', w2='14 kun · ikkinchi hafta', today='Bugun', mm='mm', ms='m/s', head_days='Kun', head_t='Sutkalik min / maks, °C',
               head_pw='Yog‘in / shamol', gust='kuchayishi', h72='72 soat', mg='Meteogramma', unc='Ikkinchi hafta: prognoz noaniqligi yuqoriroq — qiymatlar taxminiy.',
               centre='Prognoz markaz uchun', src='Manba: ECMWF Open Data · ECMWF IFS modeli', run='hisob', upd='yangilandi',
               note='Material Osmon tomonidan sonli meteorologik modellar asosida tayyorlangan va O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy ma’lumot uchun O‘zgidrometga murojaat qiling.',
               t='Harorat va shudring nuqtasi, °C', p='Yog‘in, mm: yomg‘ir · qor', w='Shamol va kuchayishi, m/s', msl='Dengiz sathidagi bosim, gPa', rh='Nisbiy namlik, %',
               c='Bulutlilik: umumiy · past, %', sd='Qor qoplami: balandligi, sm', res_note='zaxira to‘ri', minmax='min / maks', step='qadam 3 soat', mgsub='5 kun, qadam 3 soat'),
}


def deg(t):
    r = int(round(t)); return '0°' if r == 0 else (f'+{r}°' if r > 0 else f'−{-r}°')


def tcol(t): r = int(round(t)); return GOLD if r > 0 else COLD if r < 0 else NEUT
def day(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"
def num(x, n=1): return f'{x:.{n}f}'.replace('.', ',')


def font(ctx, size, bold=False):
    ctx.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(size)


def text(ctx, s, x, y, size, color=WHITE, bold=False, align='l', alpha=1.0):
    font(ctx, size, bold); e = ctx.text_extents(s)
    xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    ctx.set_source_rgba(*color[:3], alpha); ctx.move_to(xx, y); ctx.show_text(s); return e[4]


def wrap(ctx, s, x, y, size, width, color=MUTE, lh=1.32):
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


def logo(ctx, x, y, h):
    r = h * 0.36; cx = x + h * 0.5; base = y + h * 0.58
    ctx.save(); ctx.rectangle(x, y, h, base - y); ctx.clip()
    g = cairo.LinearGradient(0, base - r, 0, base); g.add_color_stop_rgb(0, 1.0, 0.80, 0.35); g.add_color_stop_rgb(1, 0.98, 0.62, 0.18)
    ctx.arc(cx, base, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (ww, c) in enumerate([(0.92, (0.45, 0.75, 1.0)), (0.62, (0.28, 0.55, 0.95))]):
        yy = base + h * (0.08 + k * 0.15); ctx.set_line_width(h * 0.09); ctx.set_source_rgb(*c)
        ctx.move_to(cx - ww * h / 2, yy); ctx.curve_to(cx - ww * h / 4, yy - h * 0.05, cx + ww * h / 4, yy - h * 0.05, cx + ww * h / 2, yy); ctx.stroke()
    text(ctx, 'osmon', x + h * 1.12, y + h * 0.72, h * 0.62, WHITE, True)


def arrow(ctx, cx, cy, deg_from, size, color=MUTE):
    """the wind's direction: the arrow points where the wind blows TO (from deg_from + 180°)"""
    a = math.radians(deg_from + 180); ctx.save(); ctx.translate(cx, cy); ctx.rotate(a)
    ctx.move_to(0, -size); ctx.line_to(size * 0.55, size * 0.7); ctx.line_to(0, size * 0.35); ctx.line_to(-size * 0.55, size * 0.7); ctx.close_path()
    ctx.set_source_rgb(*color); ctx.fill(); ctx.restore()


def canvas():
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *BG1); g.add_color_stop_rgb(1, *BG0); ctx.set_source(g); ctx.paint()
    rg = cairo.RadialGradient(W * 0.85, -60, 10, W * 0.85, -60, 620); rg.add_color_stop_rgba(0, 0.40, 0.72, 1.0, 0.16); rg.add_color_stop_rgba(1, 0.40, 0.72, 1.0, 0)
    ctx.set_source(rg); ctx.paint(); return surf, ctx


def header(ctx, P, L, title):
    logo(ctx, W - 56 - 200, 50, 58)
    nm = P['name'][L]; size = 52
    font(ctx, size, True)
    while ctx.text_extents(nm)[4] > W - 112 - 230 and size > 34: size -= 2; font(ctx, size, True)
    text(ctx, nm, 56, 100, size, WHITE, True)
    text(ctx, P['region'][L], 56, 144, 25, MUTE)
    text(ctx, title, 56, 182, 26, SKY, True)


def footer(ctx, P, L, y=H - 150):
    X = TX[L]; m = P['meta']; run = dt.datetime.fromisoformat(m['run'].replace('Z', '')); made = dt.datetime.fromisoformat(m['made'].replace('Z', '')) + dt.timedelta(hours=5)
    res = '0,1°' if m['res'] == '0p1' else f"0,25° ({X['res_note']})"
    ctx.set_source_rgba(*LINE); ctx.rectangle(56, y, W - 112, 1.5); ctx.fill()
    s1 = f"{X['src']} {res} · {X['run']} {day(run, L)} {run:%H} UTC · {X['upd']} {day(made, L)} {made:%H:%M} (UTC+5)"
    s0 = f"{X['centre']}: {P['centre'][L]} ({num(P['lat'], 2)}°, {num(P['lon'], 2)}°, {P['elev']} {'м' if L == 'ru' else 'm'})"
    y = wrap(ctx, s0, 56, y + 34, 20, W - 112, MUTE); y = wrap(ctx, s1, 56, y + 2, 20, W - 112, MUTE); wrap(ctx, X['note'], 56, y + 2, 18, W - 112, (0.55, 0.62, 0.72))


def kind_day(d, night=False):
    return WX.kind_of(d['c'], d['p'], d['s'], night, hours=24, ptype=d.get('pt'), wind_ms=d.get('w'))


def days(P, L, path, week=None):
    X = TX[L]; surf, ctx = canvas()
    D = P['days'][:7] if week in (None, 1) else P['days'][7:14]
    if not D: return False
    header(ctx, P, L, X['d7'] if week is None else X['w1' if week == 1 else 'w2'])
    y = 222; rows = D
    if week is None:
        t = D[0]; k = kind_day(t)
        rrect(ctx, 40, y, W - 80, 240, 30)
        g = cairo.LinearGradient(40, y, W - 40, y + 240); g.add_color_stop_rgb(0, 0.15, 0.29, 0.48); g.add_color_stop_rgb(1, 0.10, 0.20, 0.36); ctx.set_source(g); ctx.fill()
        WX.draw(ctx, k, 150, y + 120, 185)
        text(ctx, f"{X['today']} · {day(dt.date.fromisoformat(t['d']), L)}", 270, y + 70, 27, MUTE)
        text(ctx, WX.NAMES[k][0 if L == 'ru' else 1], 270, y + 120, 38, WHITE, True)
        tail = f" · {X['gust']} {t['g']:.0f}" if t.get('g') and t['g'] >= 10 and t['g'] > t['w'] + 3 else ''
        text(ctx, f"{num(t['p'])} {X['mm']} · {t['w']:.0f} {X['ms']}{tail}", 270, y + 170, 26, MUTE)
        text(ctx, deg(t['tmax']), W - 80, y + 124, 74, tcol(t['tmax']), True, 'r'); text(ctx, deg(t['tmin']), W - 80, y + 178, 36, tcol(t['tmin']), False, 'r')
        y += 268; rows = D[1:]
    text(ctx, X['head_days'], 56, y + 30, 21, MUTE); text(ctx, X['head_t'], 400, y + 30, 21, MUTE); text(ctx, X['head_pw'], W - 56, y + 30, 21, MUTE, align='r')
    y += 46
    lo = math.floor(min(d['tmin'] for d in D) - 1); hi = math.ceil(max(d['tmax'] for d in D) + 1)
    bottom = H - 160 - (40 if week == 2 else 0); rh = (bottom - y) / max(len(rows), 1)
    x0, x1 = 470, 730
    for d in rows:
        dd = dt.date.fromisoformat(d['d']); ctx.set_source_rgba(*LINE); ctx.rectangle(56, y, W - 112, 1.5); ctx.fill(); cy = y + rh / 2
        text(ctx, f"{WD[L][dd.weekday()]}, {dd:%d.%m}", 56, cy + 10, 29, WHITE, True)
        WX.draw(ctx, kind_day(d), 300, cy, min(rh * 0.82, 100))
        text(ctx, deg(d['tmin']), 450, cy + 10, 28, tcol(d['tmin']), False, 'r')
        rrect(ctx, x0, cy - 5, x1 - x0, 10, 5); ctx.set_source_rgba(1, 1, 1, 0.10); ctx.fill()
        a = x0 + (d['tmin'] - lo) / (hi - lo) * (x1 - x0); b = max(x0 + (d['tmax'] - lo) / (hi - lo) * (x1 - x0), a + 12)
        g = cairo.LinearGradient(x0, 0, x1, 0)
        z = (0 - lo) / (hi - lo)
        if 0 < z < 1: g.add_color_stop_rgb(0, *COLD); g.add_color_stop_rgb(z, *NEUT); g.add_color_stop_rgb(1, *WARM)
        else: g.add_color_stop_rgb(0, *(COLD if hi <= 0 else NEUT)); g.add_color_stop_rgb(1, *(NEUT if hi <= 0 else WARM))
        rrect(ctx, a, cy - 5, b - a, 10, 5); ctx.set_source(g); ctx.fill()
        if 0 < z < 1:   # the 0 °C mark on the common scale
            xz = x0 + z * (x1 - x0); ctx.set_source_rgba(1, 1, 1, 0.55); ctx.rectangle(xz - 1, cy - 14, 2, 28); ctx.fill()
        text(ctx, deg(d['tmax']), 750, cy + 10, 29, tcol(d['tmax']), True)
        text(ctx, f"{num(d['p'])} {X['mm']}", W - 56, cy - 4, 25, SKY if d['p'] >= 0.1 else MUTE, d['p'] >= 0.1, 'r')
        ws = f"{d['w']:.0f} {X['ms']}" + (f" ({d['g']:.0f})" if d.get('g') and d['g'] >= 10 and d['g'] > d['w'] + 3 else '')
        wdt = text(ctx, ws, W - 56, cy + 28, 20, MUTE, align='r')
        if d.get('dir') is not None: arrow(ctx, W - 56 - wdt - 16, cy + 21, d['dir'], 9)
        y += rh
    if week == 2: wrap(ctx, '⚠ ' + X['unc'], 56, bottom + 28, 21, W - 112, GOLD)
    footer(ctx, P, L); surf.write_to_png(str(path)); return True


def _axis_time(S):
    return [dt.datetime.fromisoformat(t) for t in S['t']]


def _bands(ctx, ts, x, top, bot):
    """night (18–06 local) darker, day lighter"""
    for i in range(len(ts) - 1):
        h = ts[i].hour; night = h >= 18 or h < 6
        ctx.set_source_rgba(1, 1, 1, 0.025 if night else 0.07); ctx.rectangle(x(i), top, x(i + 1) - x(i), bot - top); ctx.fill()


def h72(P, L, path):
    X = TX[L]; S = P['h72']; ts = _axis_time(S); n = len(ts)
    if n < 4: return False
    surf, ctx = canvas(); header(ctx, P, L, X['h72'] + ' · ' + X['step'])
    L0, R0 = 70, W - 50; x = lambda i: L0 + (R0 - L0) * i / (n - 1)
    top, bot = 300, 760; _bands(ctx, ts, x, 230, 1150)
    T = S['T']; lo = math.floor(min(T) - 2); hi = math.ceil(max(T) + 2); y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
    for i in range(0, n, 1):
        if i % 2 == 0 or n <= 13:
            k = WX.kind_of(S['C'][i], S['P'][i], S['S'][i], night=(ts[i].hour >= 18 or ts[i].hour < 6), hours=3, ptype=S['pt'][i])
            WX.draw(ctx, k, x(i), 268, 56)
    if lo < 0 < hi:   # the 0 °C line
        ctx.set_source_rgba(*COLD, 0.8); ctx.set_line_width(2); ctx.set_dash([8, 6]); ctx.move_to(L0, y(0)); ctx.line_to(R0, y(0)); ctx.stroke(); ctx.set_dash([])
        text(ctx, '0°C', L0 - 8, y(0) + 6, 18, COLD, align='r')
    ctx.set_line_width(4); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for i in range(n - 1):
        g = cairo.LinearGradient(0, y(T[i]), 0, y(T[i + 1])); g.add_color_stop_rgb(0, *tcol(T[i])); g.add_color_stop_rgb(1, *tcol(T[i + 1]))
        ctx.set_source(g); ctx.move_to(x(i), y(T[i])); ctx.line_to(x(i + 1), y(T[i + 1])); ctx.stroke()
    days = {}
    for i, t in enumerate(ts): days.setdefault(t.date(), []).append(i)
    for d, ix in days.items():   # the min / max of every day, labelled
        imx = max(ix, key=lambda i: T[i]); imn = min(ix, key=lambda i: T[i])
        for i, up in ((imx, True), (imn, False)):
            ctx.arc(x(i), y(T[i]), 7, 0, 2 * math.pi); ctx.set_source_rgb(*tcol(T[i])); ctx.fill()
            text(ctx, deg(T[i]), x(i), y(T[i]) + (-16 if up else 34), 24, tcol(T[i]), True, 'c')
    for d, ix in days.items():
        xm = (x(ix[0]) + x(ix[-1])) / 2
        if len(ix) >= 4: text(ctx, f"{WDL[L][d.weekday()].capitalize()}, {day(d, L)}" if len(ix) >= 6 else f"{WD[L][d.weekday()]}, {d:%d.%m}", xm, 222, 20, WHITE, True, 'c')
        ctx.set_source_rgba(*LINE); ctx.rectangle(x(ix[0]) - 1, 205, 2, 945); ctx.fill()
    ptop, pbot = 800, 950; pmx = max(1.0, max(S['P']) * 1.15); bw = (R0 - L0) / (n - 1) * 0.6
    text(ctx, X['p'], L0, ptop - 8, 19, MUTE)
    for i in range(1, n):
        pr, sn = S['P'][i], S['S'][i]
        if pr < 0.05: continue
        h = pr / pmx * (pbot - ptop - 20); hs = min(sn, pr) / pmx * (pbot - ptop - 20)
        ctx.set_source_rgb(*SKY); ctx.rectangle(x(i) - bw / 2, pbot - h, bw, h - hs); ctx.fill()
        ctx.set_source_rgb(0.86, 0.93, 1.0); ctx.rectangle(x(i) - bw / 2, pbot - hs, bw, hs); ctx.fill()
        if pr >= 0.3: text(ctx, num(pr), x(i), pbot - h - 6, 16, SKY, False, 'c')
    ctx.set_source_rgba(*LINE); ctx.rectangle(L0, pbot, R0 - L0, 1.5); ctx.fill()
    wtop, wbot = 990, 1120; wmx = max(6, max(S['G'] + S['W']) * 1.1); yw = lambda v: wbot - v / wmx * (wbot - wtop - 10)
    text(ctx, X['w'], L0, wtop - 8, 19, MUTE)
    ctx.set_source_rgba(*MUTE, 0.6); ctx.set_line_width(2); ctx.set_dash([4, 5])
    for i in range(n - 1): ctx.move_to(x(i), yw(S['G'][i])); ctx.line_to(x(i + 1), yw(S['G'][i + 1]))
    ctx.stroke(); ctx.set_dash([])
    ctx.set_source_rgb(*WHITE); ctx.set_line_width(3)
    for i in range(n - 1): ctx.move_to(x(i), yw(S['W'][i])); ctx.line_to(x(i + 1), yw(S['W'][i + 1]))
    ctx.stroke()
    for i in range(0, n, 2): arrow(ctx, x(i), wbot + 20, S['D'][i], 10, WHITE); text(ctx, f"{S['W'][i]:.0f}", x(i), wbot + 50, 17, MUTE, False, 'c')
    for i in range(0, n, 2): text(ctx, f"{ts[i]:%H}", x(i), 1188, 17, MUTE, False, 'c')
    footer(ctx, P, L, H - 140); surf.write_to_png(str(path)); return True


def meteogram(P, L, path):
    X = TX[L]; S = P['mg']; ts = _axis_time(S); n = len(ts)
    if n < 4: return False
    surf, ctx = canvas(); header(ctx, P, L, X['mg'] + ' · ' + X['mgsub'])
    L0, R0 = 92, W - 50; x = lambda i: L0 + (R0 - L0) * i / (n - 1)
    panels = [('t', 250, 420), ('p', 460, 565), ('w', 605, 725), ('msl', 765, 855), ('rh', 895, 970), ('c', 1010, 1090)]
    has_sd = max(S['SD']) >= 0.5
    _bands(ctx, ts, x, 215, 1140)
    def axis(top, bot, lo, hi, step, fmt=lambda v: f'{v:.0f}'):
        v = math.ceil(lo / step) * step
        while v <= hi + 1e-9:
            yy = bot - (v - lo) / (hi - lo) * (bot - top); ctx.set_source_rgba(1, 1, 1, 0.07); ctx.rectangle(L0, yy, R0 - L0, 1); ctx.fill()
            text(ctx, fmt(v), L0 - 10, yy + 6, 16, MUTE, align='r'); v += step
    def line(vals, top, bot, lo, hi, color, w=3, dash=None):
        yy = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
        ctx.set_source_rgb(*color); ctx.set_line_width(w); ctx.set_dash(dash or [])
        for i in range(n): (ctx.move_to if i == 0 else ctx.line_to)(x(i), yy(vals[i]))
        ctx.stroke(); ctx.set_dash([])
    for key, top, bot in panels:
        text(ctx, X[key], L0, top - 8, 19, MUTE)
        if key == 't':
            lo = math.floor(min(S['Td'] + S['T']) - 1); hi = math.ceil(max(S['T']) + 1); st = 2 if hi - lo <= 16 else 5
            axis(top, bot, lo, hi, st, lambda v: deg(v))
            if lo < 0 < hi: yy = bot - (0 - lo) / (hi - lo) * (bot - top); ctx.set_source_rgba(*COLD, 0.8); ctx.set_line_width(2); ctx.set_dash([8, 6]); ctx.move_to(L0, yy); ctx.line_to(R0, yy); ctx.stroke(); ctx.set_dash([])
            line(S['Td'], top, bot, lo, hi, (0.42, 0.80, 0.62), 2, [6, 5]); line(S['T'], top, bot, lo, hi, GOLD, 3.5)
        elif key == 'p':
            mx = max(1.0, max(S['P']) * 1.15); axis(top, bot, 0, mx, max(0.5, round(mx / 3, 1)), lambda v: num(v)); bw = (R0 - L0) / (n - 1) * 0.6
            for i in range(1, n):
                pr, sn = S['P'][i], min(S['S'][i], S['P'][i]); h = pr / mx * (bot - top); hs = sn / mx * (bot - top)
                if pr < 0.05: continue
                ctx.set_source_rgb(*SKY); ctx.rectangle(x(i) - bw / 2, bot - h, bw, h - hs); ctx.fill(); ctx.set_source_rgb(0.86, 0.93, 1.0); ctx.rectangle(x(i) - bw / 2, bot - hs, bw, hs); ctx.fill()
        elif key == 'w':
            mx = max(6, max(S['G'] + S['W']) * 1.1); axis(top, bot, 0, mx, 5 if mx > 12 else 2)
            line(S['G'], top, bot, 0, mx, MUTE, 2, [4, 5]); line(S['W'], top, bot, 0, mx, WHITE, 3)
            for i in range(0, n, 2): arrow(ctx, x(i), top + 14, S['D'][i], 8, SKY)
        elif key == 'msl':
            lo = math.floor(min(S['MSL']) - 1); hi = math.ceil(max(S['MSL']) + 1); axis(top, bot, lo, hi, max(1, round((hi - lo) / 3))); line(S['MSL'], top, bot, lo, hi, (0.72, 0.62, 0.95), 3)
        elif key == 'rh':
            axis(top, bot, 0, 100, 50); line(S['RH'], top, bot, 0, 100, (0.42, 0.80, 0.62), 3)
        elif key == 'c':
            axis(top, bot, 0, 100, 50)
            for vals, a in ((S['C'], 0.35), (S['LC'], 0.6)):
                yy = lambda v: bot - v / 100 * (bot - top); ctx.move_to(x(0), bot)
                for i in range(n): ctx.line_to(x(i), yy(vals[i]))
                ctx.line_to(x(n - 1), bot); ctx.close_path(); ctx.set_source_rgba(0.80, 0.85, 0.92, a); ctx.fill()
    if has_sd:
        text(ctx, X['sd'] + f" · {X['minmax']} {min(S['SD']):.0f} / {max(S['SD']):.0f}", R0, 1003, 17, (0.86, 0.93, 1.0), align='r')
    days = {}
    for i, t in enumerate(ts): days.setdefault(t.date(), []).append(i)
    for d, ix in days.items():
        ctx.set_source_rgba(1, 1, 1, 0.16); ctx.rectangle(x(ix[0]) - 1, 215, 2, 925); ctx.fill()
        if len(ix) >= 4: text(ctx, f"{WD[L][d.weekday()]} {d:%d.%m}", (x(ix[0]) + x(ix[-1])) / 2, 1130, 18, WHITE, True, 'c')
    for i in range(0, n, 4): text(ctx, f"{ts[i]:%H}", x(i), 1158, 15, MUTE, False, 'c')
    footer(ctx, P, L, H - 140); surf.write_to_png(str(path)); return True
