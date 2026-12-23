"""Osmon · the 14 days in «Arctic Blue» (the owner's mockup, 23.12.2026): 1080 × 1600, an icy light-blue gradient, white rounded cards, navy text,
the Osmon logo top right, two cards of 7 days (the second: «Повышенная неопределённость»), full weekday and month names, the min / max with the range
bar on ONE scale for all 14 days (computed from the forecast, with the 0 °C mark: blue below, gold above), the daily precipitation and the max wind.
  frame(P, L, t=None) → a cairo surface; t = seconds of the animation (None = the still picture): the ranges grow out of the 0 °C mark, row by row,
  during the first 3 s; the text never moves.
  still(P, L, path); film(P, L, mp4, gif)   12 s: 3 s of animation, 9 s still. Real ECMWF IFS values only.
"""
import datetime as dt, math, pathlib, subprocess, sys, tempfile
import cairocffi as cairo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'brand')); import wxicons as WX
W, H = 1080, 1600
INK = (0.07, 0.17, 0.29); SUB = (0.33, 0.42, 0.52); BLUE_T = (0.12, 0.42, 0.70); ROW = (0.95, 0.97, 0.99); TRACK = (0.88, 0.91, 0.94)
COLD = (0.13, 0.47, 0.80); COLD2 = (0.29, 0.62, 0.88); GOLD = (0.95, 0.70, 0.22); WARMT = (0.80, 0.45, 0.06); RAIN = (0.10, 0.45, 0.80)
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}
WDL = {'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'], 'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba']}
TX = {'ru': dict(t='Прогноз на 14 дней', day='День', mm_='Мин. / макс., °C', night='Ночью', dayt='Днём', win='Ночью — с 21:00 до 09:00, днём — с 09:00 до 21:00 (UTC+5); прочерк — ночь уже прошла', pr='Осадки', wind='Ветер', unc='Повышенная неопределённость', mm='мм', ms='м/с',
                 below='Ниже 0 °C', above='Выше 0 °C', scale='Единая шкала', src='ECMWF IFS', run='прогон', upd='обновлено', res2='резервная сетка',
                 note='Модельный прогноз для центра района. Не является официальным прогнозом Узгидромета.'),
      'uz': dict(t='14 kunlik prognoz', day='Kun', mm_='Min. / maks., °C', night='Kechasi', dayt='Kunduzi', win='Kechasi — 21:00 dan 09:00 gacha, kunduzi — 09:00 dan 21:00 gacha (UTC+5); chiziqcha — tun o‘tib ketgan', pr='Yog‘in', wind='Shamol', unc='Noaniqlik yuqoriroq', mm='mm', ms='m/s',
                 below='0 °C dan past', above='0 °C dan yuqori', scale='Umumiy shkala', src='ECMWF IFS', run='hisob', upd='yangilandi', res2='zaxira to‘ri',
                 note='Tuman markazi uchun model prognozi. O‘zgidrometning rasmiy prognozi hisoblanmaydi.')}


def deg(t): r = int(round(t)); return '0°' if r == 0 else (f'+{r}°' if r > 0 else f'−{-r}°')
def tcol(t): r = int(round(t)); return WARMT if r > 0 else COLD if r < 0 else SUB
def num(x): return f'{x:.1f}'.replace('.', ',')
def dname(d, L, year=False): return (f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}") + (f" {d.year}" + ('' if L == 'uz' else '') if year else '')
def ease(x): x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3


def font(ctx, size, bold=False):
    ctx.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(size)


def text(ctx, s, x, y, size, color=INK, bold=False, align='l'):
    font(ctx, size, bold); e = ctx.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    ctx.set_source_rgb(*color); ctx.move_to(xx, y); ctx.show_text(s); return e[4]


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path(); ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); ctx.close_path()


def card(ctx, x, y, w, h, r=26):
    ctx.save(); rrect(ctx, x, y + 4, w, h, r); ctx.set_source_rgba(0.10, 0.30, 0.50, 0.07); ctx.fill(); rrect(ctx, x, y, w, h, r); ctx.set_source_rgb(1, 1, 1); ctx.fill(); ctx.restore()


def logo(ctx, cx, top, s=1.0):
    """the Osmon mark (sun over the horizon) with the word under it, for a light background"""
    r = 30 * s; base = top + 62 * s
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(4 * s); ctx.set_source_rgb(0.98, 0.70, 0.18)
    for k in range(7):
        a = math.pi + k * math.pi / 6
        ctx.move_to(cx + math.cos(a) * r * 1.35, base + math.sin(a) * r * 1.35); ctx.line_to(cx + math.cos(a) * r * 1.65, base + math.sin(a) * r * 1.65); ctx.stroke()
    ctx.rectangle(cx - 60 * s, top - 20, 120 * s, base - top + 20); ctx.clip()
    g = cairo.RadialGradient(cx - r * 0.3, base - r * 0.5, r * 0.1, cx, base, r); g.add_color_stop_rgb(0, 1.0, 0.86, 0.45); g.add_color_stop_rgb(1, 0.97, 0.62, 0.15)
    ctx.arc(cx, base, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (ww, c) in enumerate([(1.0, (0.22, 0.56, 0.90)), (0.66, (0.12, 0.38, 0.72))]):
        yy = base + (6 + k * 9) * s; ctx.set_line_width(5 * s); ctx.set_source_rgb(*c)
        ctx.move_to(cx - 50 * s * ww, yy); ctx.curve_to(cx - 20 * s * ww, yy - 5 * s, cx + 20 * s * ww, yy - 5 * s, cx + 50 * s * ww, yy); ctx.stroke()
    ctx.restore()
    text(ctx, 'osmon', cx, base + 66 * s, 44 * s, INK, True, 'c')


def frame(P, L, t=None):
    X = TX[L]; D = P['days'][:14]; surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, W * 0.3, H); g.add_color_stop_rgb(0, 0.90, 0.95, 0.99); g.add_color_stop_rgb(1, 0.95, 0.97, 0.99); ctx.set_source(g); ctx.paint()
    # the header card: icy blue, a soft white arc behind the logo
    ctx.save(); rrect(ctx, 36, 32, W - 72, 218, 30); ctx.clip()
    hg = cairo.LinearGradient(36, 32, W - 36, 250); hg.add_color_stop_rgb(0, 0.80, 0.91, 0.98); hg.add_color_stop_rgb(1, 0.88, 0.95, 0.99); ctx.set_source(hg); ctx.paint()
    ctx.arc(W + 120, 420, 420, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.45); ctx.fill(); ctx.restore()
    d0, d1 = dt.date.fromisoformat(D[0]['d']), dt.date.fromisoformat(D[-1]['d'])
    text(ctx, P['region'][L].upper(), 72, 82, 21, BLUE_T, True)
    nm = P['name'][L]; size = 54
    while True:
        font(ctx, size, True)
        if ctx.text_extents(nm)[4] <= W - 72 - 72 - 230 or size <= 36: break
        size -= 2
    text(ctx, nm, 72, 142, size, INK, True)
    text(ctx, X['t'], 72, 190, 32, BLUE_T, True)
    yr = lambda d: f"{dname(d, L)} {d.year}" if L == 'ru' else f"{d.year}-yil {dname(d, L)}"
    text(ctx, f"{yr(d0)} — {yr(d1)}", 72, 226, 23, SUB)
    logo(ctx, W - 160, 52, 1.0)
    # one scale for all 14 days, from the forecast itself
    # night (21:00 → 09:00) and day (09:00 → 21:00) temperatures (the owner, 23.12.2026); the older files have only min / max
    NT = lambda d: d.get('tn_n') if 'tn_n' in d or 'tx_d' in d else d['tmin']
    DT = lambda d: d.get('tx_d') if 'tn_n' in d or 'tx_d' in d else d['tmax']
    vals = [v for d in D for v in (NT(d), DT(d)) if v is not None]
    lo = math.floor(min(vals) - 1); hi = math.ceil(max(vals) + 1); lo = min(lo, -1); hi = max(hi, 1)
    bx0, bx1 = 450, 694; sx = lambda v: bx0 + (v - lo) / (hi - lo) * (bx1 - bx0); x0 = sx(0)
    def week(y, rows, title, unc, k0):
        card(ctx, 36, y, W - 72, 548)
        text(ctx, title, 66, y + 46, 28, INK, True)
        if unc:
            w_ = (lambda s: (font(ctx, 18, True), ctx.text_extents(s)[4])[1])(X['unc']) + 30
            rrect(ctx, W - 66 - w_, y + 18, w_, 38, 19); ctx.set_source_rgb(0.88, 0.93, 0.98); ctx.fill(); text(ctx, X['unc'], W - 66 - w_ / 2, y + 43, 18, (0.20, 0.36, 0.55), True, 'c')
        hy = y + 84; text(ctx, X['day'], 66, hy, 19, SUB, True); text(ctx, X['night'], 400, hy, 19, SUB, True, 'c'); text(ctx, '°C', 572, hy, 19, SUB, True, 'c'); text(ctx, X['dayt'], 742, hy, 19, SUB, True, 'c'); text(ctx, X['pr'], 834, hy, 19, SUB, True, 'c'); text(ctx, X['wind'], 968, hy, 19, SUB, True, 'c')
        ctx.set_source_rgb(*TRACK); ctx.rectangle(66, hy + 14, W - 132, 1.5); ctx.fill()
        ry = hy + 24
        for k, d in enumerate(rows):
            dd = dt.date.fromisoformat(d['d']); cy = ry + 31
            if k % 2 == 0: rrect(ctx, 56, ry, W - 112, 60, 12); ctx.set_source_rgb(*ROW); ctx.fill()
            text(ctx, WDL[L][dd.weekday()], 68, cy - 2, 23, INK, True); text(ctx, dname(dd, L), 68, cy + 20, 16, SUB)
            kk = WX.kind_of(d['c'], d['p'], d['s'], False, hours=24, ptype=d.get('pt'), wind_ms=d.get('w')); WX.draw(ctx, kk, 334, cy, 62, 'light')
            tn, tx = NT(d), DT(d)
            text(ctx, deg(tn) if tn is not None else '—', 432, cy + 9, 25, tcol(tn) if tn is not None else SUB, True, 'r')
            rrect(ctx, bx0, cy - 4, bx1 - bx0, 8, 4); ctx.set_source_rgb(*TRACK); ctx.fill()
            ctx.set_source_rgba(*SUB, 0.55); ctx.rectangle(x0 - 1, cy - 11, 2, 22); ctx.fill()   # 0 °C
            f = 1.0 if t is None else ease((t - 0.25 - (k0 + k) * 0.13) / 0.9)   # the ranges grow from 0 °C, row after row, within 3 s
            vv = [v for v in (tn, tx) if v is not None]
            if f > 0 and vv:
                a = x0 + (sx(min(vv)) - x0) * f; b_ = x0 + (sx(max(vv)) - x0) * f
                if a < x0: ctx.set_source_rgb(*COLD2); rrect(ctx, a, cy - 4, min(b_, x0) - a, 8, 4); ctx.fill()
                if b_ > x0: ctx.set_source_rgb(*GOLD); rrect(ctx, max(a, x0), cy - 4, b_ - max(a, x0), 8, 4); ctx.fill()
                for v in vv:
                    xv = x0 + (sx(v) - x0) * f
                    ctx.arc(xv, cy, 6.5, 0, 2 * math.pi); ctx.set_source_rgb(*(COLD if v < 0 else GOLD if v > 0 else SUB)); ctx.fill()
            text(ctx, deg(tx) if tx is not None else '—', 718, cy + 9, 25, tcol(tx) if tx is not None else SUB, True)
            pr = d['p']; text(ctx, f"{'0' if pr < 0.05 else num(pr)} {X['mm']}", 834, cy + 8, 23, RAIN if pr >= 0.05 else SUB, pr >= 0.05, 'c')
            text(ctx, f"{d['w']:.0f} {X['ms']}", 968, cy + 8, 23, INK, False, 'c')
            ry += 63
    def span(rows):
        a, b_ = dt.date.fromisoformat(rows[0]['d']), dt.date.fromisoformat(rows[-1]['d'])
        if a.month == b_.month: return f"{a.day}–{dname(b_, L)}" if L == 'ru' else f"{a.day}–{dname(b_, L)}"
        return f"{dname(a, L)} – {dname(b_, L)}"
    week(268, D[:7], span(D[:7]), False, 0)
    if len(D) > 7: week(834, D[7:14], span(D[7:14]), True, 7)
    # the legend and the source
    rrect(ctx, 36, 1400, W - 72, 86, 22); ctx.set_source_rgba(1, 1, 1, 0.65); ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(8)
    ctx.set_source_rgb(*COLD2); ctx.move_to(72, 1431); ctx.line_to(112, 1431); ctx.stroke(); text(ctx, X['below'], 124, 1438, 19, (0.20, 0.36, 0.55), True)
    ctx.set_source_rgb(*GOLD); ctx.move_to(292, 1431); ctx.line_to(332, 1431); ctx.stroke(); text(ctx, X['above'], 344, 1438, 19, (0.20, 0.36, 0.55), True)
    text(ctx, f"{X['scale']}: {deg(lo).rstrip('°')}…{deg(hi).rstrip('°')} °C", W - 66, 1438, 19, SUB, False, 'r')
    text(ctx, X['win'], 72, 1471, 16, SUB)
    m = P['meta']; run = dt.datetime.fromisoformat(m['run'].replace('Z', '')); made = dt.datetime.fromisoformat(m['made'].replace('Z', '')) + dt.timedelta(hours=5)
    res = '0,1°' if m['res'] == '0p1' else f"0,25° ({X['res2']})"
    text(ctx, f"{X['src']} {res} · {X['run']} {dname(run.date(), L)} {run:%H} UTC · {X['upd']} {dname(made.date(), L)} {made:%H:%M} (UTC+5)", 54, 1526, 18, INK, True)
    text(ctx, X['note'], 54, 1556, 18, SUB)
    return surf


def still(P, L, path): frame(P, L).write_to_png(str(path)); return True


def film(P, L, mp4, gif=None, fps=30):
    """12 s: the first 3 s the ranges grow (rendered frame by frame), then the still picture held for 9 s (no re-render, no flicker)"""
    tmp = pathlib.Path(tempfile.mkdtemp())
    n = 3 * fps
    for i in range(n + 1): frame(P, L, i / fps).write_to_png(str(tmp / f'f{i:03d}.png'))
    vf = f"tpad=stop_mode=clone:stop_duration={12 - (n + 1) / fps:.4f},format=yuv420p"
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', str(tmp / 'f%03d.png'), '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16',
                    '-movflags', '+faststart', '-r', str(fps), str(mp4)], check=True)
    if gif:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', str(tmp / 'f%03d.png'), '-filter_complex',
                        f"[0]fps=15,tpad=stop_mode=clone:stop_duration={12 - (n + 1) / fps:.4f},split[a][b];[a]palettegen=max_colors=200:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                        '-loop', '0', str(gif)], check=True)
    return True
