"""Osmon district pictures for the phone: vertical 1080×1350, navy / sky blue / white / gold, the Osmon icon set.
  card_days(days, meta, L, path)  — 7 days (today on top + 6 rows) or 14 days (two pictures: 1–7 and 8–14)
  days: [{d: date, tmax, tmin, p, s, w, c}],  meta: {name, region, place, elev, run (UTC datetime), res}"""
import datetime as dt, math, pathlib, sys
import cairocffi as cairo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'brand')); import wxicons as WX
ROOT = pathlib.Path(__file__).resolve().parents[2]
W, H = 1080, 1350
BG0 = (0.055, 0.105, 0.19); BG1 = (0.09, 0.16, 0.27); PANEL = (0.12, 0.21, 0.34); LINE = (1, 1, 1, 0.08)
WHITE = (1, 1, 1); MUTE = (0.66, 0.73, 0.82); SKY = (0.40, 0.72, 1.0); GOLDT = (1.0, 0.78, 0.33); COLD = (0.45, 0.72, 1.0); WARM = (1.0, 0.62, 0.30)
WD = {'ru': ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 'uz': ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']}
WDL = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']}
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
SKYT = {'clear': ('Ясно', 'Ochiq'), 'few': ('Малооблачно', 'Kam bulutli'), 'partly': ('Переменная облачность', 'O‘zgaruvchan bulutli'),
        'cloudy': ('Облачно', 'Bulutli'), 'overcast': ('Пасмурно', 'Qorong‘i bulutli'), 'rain_light': ('Небольшой дождь', 'Yengil yomg‘ir'),
        'rain': ('Дождь', 'Yomg‘ir'), 'snow_light': ('Небольшой снег', 'Yengil qor'), 'snow': ('Снег', 'Qor'), 'sleet': ('Мокрый снег', 'Qor aralash yomg‘ir'),
        'fog': ('Туман', 'Tuman'), 'thunder': ('Гроза', 'Momaqaldiroq')}


def deg(t):
    r = int(round(t)); return '0°' if r == 0 else (f'+{r}°' if r > 0 else f'−{-r}°')


def day(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"


def font(ctx, size, bold=False):
    ctx.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(size)


def text(ctx, s, x, y, size, color=WHITE, bold=False, align='l', alpha=1.0):
    font(ctx, size, bold); e = ctx.text_extents(s)
    xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    ctx.set_source_rgba(*color[:3], alpha); ctx.move_to(xx, y); ctx.show_text(s); return e[4]


def wrap(ctx, s, x, y, size, width, color=MUTE, lh=1.35):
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
    """the Osmon mark (sun over the horizon) drawn in vector, + the word"""
    r = h * 0.36; cx = x + h * 0.5; base = y + h * 0.58
    ctx.save(); ctx.rectangle(x, y, h, base - y); ctx.clip()
    g = cairo.LinearGradient(0, base - r, 0, base); g.add_color_stop_rgb(0, 1.0, 0.80, 0.35); g.add_color_stop_rgb(1, 0.98, 0.62, 0.18)
    ctx.arc(cx, base, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (ww, c) in enumerate([(0.92, (0.45, 0.75, 1.0)), (0.62, (0.28, 0.55, 0.95))]):
        yy = base + h * (0.08 + k * 0.15); ctx.set_line_width(h * 0.09); ctx.set_source_rgb(*c)
        ctx.move_to(cx - ww * h / 2, yy); ctx.curve_to(cx - ww * h / 4, yy - h * 0.05, cx + ww * h / 4, yy - h * 0.05, cx + ww * h / 2, yy); ctx.stroke()
    text(ctx, 'osmon', x + h * 1.12, y + h * 0.72, h * 0.62, WHITE, True)


def kind(d, night=False):
    return WX.kind_of(d['c'], d['p'], d['s'], night)


def sky_text(k, L):
    base = k.replace('_day', '').replace('_night', ''); return SKYT[base][0 if L == 'ru' else 1]


def background(ctx):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *BG1); g.add_color_stop_rgb(1, *BG0); ctx.set_source(g); ctx.paint()
    rg = cairo.RadialGradient(W * 0.85, -60, 10, W * 0.85, -60, 620); rg.add_color_stop_rgba(0, 0.40, 0.72, 1.0, 0.16); rg.add_color_stop_rgba(1, 0.40, 0.72, 1.0, 0)
    ctx.set_source(rg); ctx.paint()


def footer(ctx, meta, L, y):
    ru = L == 'ru'; run = meta['run']
    s1 = (f"Источник: ECMWF Open Data · модель ECMWF IFS {meta['res']} · прогон {run.day} {MON['ru'][run.month - 1]} {run:%H} UTC" if ru else
          f"Manba: ECMWF Open Data · ECMWF IFS {meta['res']} modeli · {run.day}-{MON['uz'][run.month - 1]} {run:%H} UTC hisobi")
    s2 = ('Модельный прогноз для центра района, не официальный прогноз Узгидромета. За официальной информацией — Узгидромет.' if ru else
          'Tuman markazi uchun model prognozi, O‘zgidrometning rasmiy prognozi emas. Rasmiy ma’lumot — O‘zgidrometda.')
    ctx.set_source_rgba(*LINE); ctx.rectangle(56, y, W - 112, 1.5); ctx.fill()
    y = wrap(ctx, s1, 56, y + 40, 21, W - 112, MUTE); wrap(ctx, s2, 56, y + 2, 21, W - 112, MUTE)


def card_days(days, meta, L, path, part=None):
    """days[0] is 'today' (the big block) when part is None; part = (k, n) for the 14-day pictures"""
    ru = L == 'ru'
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf); background(ctx)
    logo(ctx, W - 56 - 200, 52, 58)
    text(ctx, meta['name'], 56, 100, 54, WHITE, True)
    a, b = days[0]['d'], days[-1]['d']
    span = (f"{a.day}–{day(b, L)}" if L == 'ru' else f"{a.day}–{day(b, L)}") if a.month == b.month else f"{day(a, L)} – {day(b, L)}"
    n = len(days) if part is None else 14
    sub = f"{meta['region']} · {span}" if ru else f"{meta['region']} · {span}"
    text(ctx, sub, 56, 146, 26, MUTE)
    text(ctx, (f"Прогноз на {n} дней" if ru else f"{n} kunlik prognoz") + (f" · {part[0]}/{part[1]}" if part else ''), 56, 184, 26, SKY, True)
    y = 222
    rows = days
    if part is None:                                   # today: the big block
        t = days[0]; k = kind(t)
        rrect(ctx, 40, y, W - 80, 250, 30)
        g = cairo.LinearGradient(40, y, W - 40, y + 250); g.add_color_stop_rgb(0, 0.15, 0.29, 0.48); g.add_color_stop_rgb(1, 0.10, 0.20, 0.36); ctx.set_source(g); ctx.fill()
        WX.draw(ctx, k, 150, y + 125, 190)
        text(ctx, (f"Сегодня · {day(t['d'], L)}" if ru else f"Bugun · {day(t['d'], L)}"), 270, y + 72, 28, MUTE)
        text(ctx, sky_text(k, L), 270, y + 124, 40, WHITE, True)
        text(ctx, (f"Осадки {t['p']:.1f} мм · ветер до {t['w']:.0f} м/с" if ru else f"Yog‘in {t['p']:.1f} mm · shamol {t['w']:.0f} m/s gacha").replace('.', ','), 270, y + 176, 27, MUTE)
        text(ctx, deg(t['tmax']), W - 80, y + 128, 76, GOLDT, True, 'r')
        text(ctx, deg(t['tmin']), W - 80, y + 182, 38, COLD, False, 'r')
        y += 280; rows = days[1:]
    # the table head
    text(ctx, 'День' if ru else 'Kun', 56, y + 30, 22, MUTE)
    text(ctx, 'Ночь / день, °C' if ru else 'Tun / kun, °C', 420, y + 30, 22, MUTE)
    text(ctx, 'Осадки' if ru else 'Yog‘in', W - 56, y + 30, 22, MUTE, align='r')
    y += 50
    lo = min(d['tmin'] for d in days); hi = max(d['tmax'] for d in days); lo, hi = math.floor(lo - 1), math.ceil(hi + 1)
    rh = (H - 150 - y) / len(rows)
    for d in rows:
        ctx.set_source_rgba(*LINE); ctx.rectangle(56, y, W - 112, 1.5); ctx.fill()
        cy = y + rh / 2
        text(ctx, f"{WD[L][d['d'].weekday()]}, {d['d']:%d.%m}", 56, cy + 11, 31, WHITE, True)
        WX.draw(ctx, kind(d), 300, cy, rh * 0.82)
        text(ctx, deg(d['tmin']), 445, cy + 11, 29, COLD, False, 'r')
        x0, x1 = 465, 745
        rrect(ctx, x0, cy - 5, x1 - x0, 10, 5); ctx.set_source_rgba(1, 1, 1, 0.10); ctx.fill()
        a = x0 + (d['tmin'] - lo) / (hi - lo) * (x1 - x0); b = x0 + (d['tmax'] - lo) / (hi - lo) * (x1 - x0); b = max(b, a + 12)
        g = cairo.LinearGradient(x0, 0, x1, 0); g.add_color_stop_rgb(0, *COLD); g.add_color_stop_rgb(1, *WARM)
        rrect(ctx, a, cy - 5, b - a, 10, 5); ctx.set_source(g); ctx.fill()
        text(ctx, deg(d['tmax']), 768, cy + 11, 31, GOLDT if d['tmax'] > 0 else WHITE, True)
        pm = f"{d['p']:.1f}".replace('.', ',') + (' мм' if ru else ' mm')
        text(ctx, pm, W - 56, cy - 2, 26, SKY if d['p'] >= 0.1 else MUTE, d['p'] >= 0.1, 'r')
        text(ctx, f"{d['w']:.0f} " + ('м/с' if ru else 'm/s'), W - 56, cy + 30, 21, MUTE, align='r')
        y += rh
    footer(ctx, meta, L, H - 140)
    surf.write_to_png(str(path))


if __name__ == '__main__':                 # a local test with fixed numbers
    import random
    t0 = dt.date(2026, 12, 23); random.seed(3)
    vals = [(2, 0, .1, 0, 2, 90), (2, 0, .2, 0, 3, 85), (2, -2, .2, 0, 4, 80), (1, -3, .5, .5, 2, 95), (2, -3, 0, 0, 2, 75), (5, -1, 0, 0, 3, 35), (7, -1, 0, 0, 3, 5),
            (9, 1, 0, 0, 2, 80), (7, 4, 1.7, 0, 8, 95), (4, 0, 2.9, 0.3, 7, 95), (6, -1, 0, 0, 4, 50), (7, -1, 0, 0, 2, 45), (7, -1, 0, 0, 1, 30), (6, -1, 0, 0, 2, 60)]
    days = [dict(d=t0 + dt.timedelta(days=i), tmax=a, tmin=b, p=p, s=s, w=w, c=c) for i, (a, b, p, s, w, c) in enumerate(vals)]
    meta = dict(name='Термезский район', region='Сурхандарьинская обл.', run=dt.datetime(2026, 12, 23, 0), res='0,25°')
    card_days(days[:7], meta, 'ru', '/tmp/c7_ru.png')
    card_days(days[7:], meta, 'ru', '/tmp/c14b_ru.png', part=(2, 2))
    meta['name'] = 'Termiz tumani'; meta['region'] = 'Surxondaryo viloyati'; card_days(days[:7], meta, 'uz', '/tmp/c7_uz.png')
